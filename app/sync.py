from urllib.parse import urljoin, urlsplit

import httpx
from pydantic import ValidationError

from app.classifier import classify_error
from app.database import RecordStore
from app.mapping import MappingServiceUnavailable, MappingSuggester
from app.models import AuthConfig, MappingSuggestion, StandardRecord, SyncRequest


class SyncFailure(Exception):
    def __init__(self, category: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.category = category
        self.status_code = status_code


class ConnectorSyncService:
    def __init__(
        self,
        store: RecordStore,
        mapping_suggester: MappingSuggester | None = None,
        http_client: httpx.AsyncClient | None = None,
        max_pages: int = 1000,
    ):
        self.store = store
        self.mapping_suggester = mapping_suggester or MappingSuggester()
        self.http_client = http_client
        self.max_pages = max_pages

    async def sync(self, request: SyncRequest) -> dict:
        owns_client = self.http_client is None
        client = self.http_client or httpx.AsyncClient(timeout=15.0)
        try:
            payloads = await self._fetch_all(client, str(request.source_api_url), request.auth)
            source_fields = {
                str(key)
                for payload in payloads
                for key in payload
            }
            if not source_fields:
                raise SyncFailure("schema_error", "The API returned no record fields")
            try:
                mapping = await self.mapping_suggester.suggest(source_fields)
                mapping.validate_source_fields(source_fields)
                records = [self._map_record(payload, mapping) for payload in payloads]
            except MappingServiceUnavailable as exc:
                raise SyncFailure("schema_error", str(exc), 503) from exc
            except (ValueError, ValidationError) as exc:
                raise SyncFailure("schema_error", f"Invalid field mapping or record: {exc}") from exc

            synced = self.store.insert_records(request.source, records)
            return {
                "source": request.source,
                "records_synced": synced,
                "mapping_status": "validated",
                "error_category": None,
                "sync_status": "success",
            }
        finally:
            if owns_client:
                await client.aclose()

    async def _fetch_all(
        self, client: httpx.AsyncClient, initial_url: str, auth: AuthConfig | None
    ) -> list[dict]:
        headers: dict[str, str] = {}
        params: dict[str, str | int] = {}
        http_auth: httpx.BasicAuth | None = None
        if auth:
            if auth.scheme == "bearer":
                headers["Authorization"] = f"Bearer {auth.token}"
            elif auth.scheme == "api_key" and auth.api_key_in == "header":
                headers[auth.api_key_name] = auth.token or ""
            elif auth.scheme == "api_key":
                params[auth.api_key_name] = auth.token or ""
            else:
                http_auth = httpx.BasicAuth(auth.username or "", auth.password or "")

        current_url = initial_url
        current_params = params or None
        records: list[dict] = []
        seen_requests: set[tuple[str, tuple[tuple[str, str | int], ...]]] = set()
        page = 1
        for _ in range(self.max_pages):
            request_key = (
                current_url,
                tuple(sorted((current_params or {}).items())),
            )
            if request_key in seen_requests:
                raise SyncFailure("schema_error", "Pagination repeated a URL")
            seen_requests.add(request_key)
            try:
                response = await client.get(
                    current_url,
                    headers=headers,
                    params=current_params,
                    auth=http_auth,
                )
                response.raise_for_status()
                data = response.json()
            except httpx.TimeoutException as exc:
                raise SyncFailure("timeout", str(exc), 504) from exc
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                category = (
                    "authentication" if status in (401, 403)
                    else "rate_limit" if status == 429
                    else classify_error(f"HTTP {status} {exc}")
                )
                raise SyncFailure(category, f"Source API returned HTTP {status}") from exc
            except httpx.RequestError as exc:
                raise SyncFailure(classify_error(str(exc)), str(exc), 502) from exc
            except ValueError as exc:
                raise SyncFailure("schema_error", "Source API returned invalid JSON") from exc

            page_records, next_url, next_page, has_more = self._extract_page(data)
            records.extend(page_records)
            if next_url:
                resolved_url = urljoin(current_url, next_url)
                if urlsplit(resolved_url)[:2] != urlsplit(initial_url)[:2]:
                    raise SyncFailure(
                        "schema_error", "Pagination links must remain on the source API origin"
                    )
                current_url = resolved_url
                current_params = None
            elif next_page is not None:
                page = next_page
                current_params = {**params, "page": page}
            elif has_more:
                page += 1
                current_params = {**params, "page": page}
            else:
                return records
        raise SyncFailure("schema_error", f"Pagination exceeded {self.max_pages} pages")

    @staticmethod
    def _extract_page(data: object) -> tuple[list[dict], str | None, int | None, bool]:
        if isinstance(data, list):
            raw_records, metadata = data, {}
        elif isinstance(data, dict):
            metadata = data
            raw_records = next(
                (data[key] for key in ("items", "results", "records", "data") if key in data),
                None,
            )
        else:
            raw_records, metadata = None, {}
        if not isinstance(raw_records, list) or not all(
            isinstance(record, dict) for record in raw_records
        ):
            raise SyncFailure("schema_error", "Source response must contain a list of JSON objects")

        next_value = metadata.get("next")
        if isinstance(next_value, str) and next_value:
            next_url = next_value
        else:
            next_url = None
        raw_next_page = metadata.get("next_page")
        next_page = raw_next_page if isinstance(raw_next_page, int) else None
        has_more = metadata.get("has_more") is True
        return raw_records, next_url, next_page, has_more

    @staticmethod
    def _map_record(payload: dict, mapping: MappingSuggestion) -> StandardRecord:
        mapped = {
            target: payload[source]
            for target, source in mapping.model_dump().items()
            if source is not None and source in payload
        }
        if "id" in mapped:
            mapped["id"] = str(mapped["id"])
        try:
            return StandardRecord.model_validate(mapped)
        except ValidationError as exc:
            raise ValueError(f"Record does not satisfy the target schema: {exc}") from exc
