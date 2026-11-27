import httpx
from fastapi.testclient import TestClient

from app.database import RecordStore
from app.main import create_app
from app.models import MappingSuggestion
from app.sync import ConnectorSyncService


class FakeMappingSuggester:
    def __init__(self, mapping=None):
        self.mapping = mapping or {
            "id": "id",
            "name": "full_name",
            "email": "email",
            "company": "company",
            "created_at": None,
        }

    async def suggest(self, source_fields):
        suggestion = MappingSuggestion.model_validate(self.mapping)
        return suggestion.validate_source_fields(source_fields)


def make_client(tmp_path, handler, mapping=None):
    transport = httpx.MockTransport(handler)
    api_client = httpx.AsyncClient(transport=transport)
    service = ConnectorSyncService(
        store=RecordStore(tmp_path / "records.sqlite"),
        mapping_suggester=FakeMappingSuggester(mapping),
        http_client=api_client,
    )
    return TestClient(create_app(service))


def test_pagination_and_duplicate_records_are_persisted_once(tmp_path):
    pages = {
        1: {
            "items": [
                {"id": 1, "full_name": "Ada", "email": "ada@example.com"},
                {"id": 2, "full_name": "Lin", "email": "lin@example.com"},
            ],
            "has_more": True,
        },
        2: {
            "items": [
                {"id": 2, "full_name": "Lin", "email": "lin@example.com"},
                {"id": 3, "full_name": "Grace", "email": "grace@example.com"},
            ],
            "has_more": False,
        },
    }

    def handler(request):
        page = int(request.url.params.get("page", "1"))
        return httpx.Response(200, json=pages[page])

    with make_client(tmp_path, handler) as client:
        response = client.post(
            "/connectors/sync",
            json={"source": "sample_crm", "source_api_url": "https://crm.test/contacts"},
        )

    assert response.status_code == 200
    assert response.json() == {
        "source": "sample_crm",
        "records_synced": 3,
        "mapping_status": "validated",
        "error_category": None,
        "sync_status": "success",
    }


def test_records_already_in_sqlite_are_not_inserted_again(tmp_path):
    store = RecordStore(tmp_path / "records.sqlite")
    service = ConnectorSyncService(
        store=store,
        mapping_suggester=FakeMappingSuggester(),
        http_client=httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json={"items": [{"id": 1, "full_name": "Ada"}]},
                )
            )
        ),
    )

    with TestClient(create_app(service)) as client:
        first = client.post(
            "/connectors/sync",
            json={"source": "sample_crm", "source_api_url": "https://crm.test/contacts"},
        )
        second = client.post(
            "/connectors/sync",
            json={"source": "sample_crm", "source_api_url": "https://crm.test/contacts"},
        )
    assert first.json()["records_synced"] == 1
    assert second.json()["records_synced"] == 0
    assert store.count_records("sample_crm") == 1


def test_invalid_mapping_is_reported_as_schema_error(tmp_path):
    def handler(request):
        return httpx.Response(
            200, json={"items": [{"id": 1, "full_name": "Ada"}]}
        )

    with make_client(
        tmp_path, handler, mapping={"id": "missing_id", "name": "full_name"}
    ) as client:
        response = client.post(
            "/connectors/sync",
            json={"source": "sample_crm", "source_api_url": "https://crm.test/contacts"},
        )
    assert response.status_code == 502
    assert response.json()["detail"]["error_category"] == "schema_error"


def test_failed_source_request_is_classified_as_authentication(tmp_path):
    def handler(request):
        return httpx.Response(401, json={"error": "unauthorized"})

    with make_client(tmp_path, handler) as client:
        response = client.post(
            "/connectors/sync",
            json={"source": "sample_crm", "source_api_url": "https://crm.test/contacts"},
        )
    assert response.status_code == 502
    assert response.json()["detail"]["error_category"] == "authentication"


def test_error_classifier_covers_all_connector_categories():
    from app.classifier import classify_error

    assert classify_error("HTTP 429 too many requests rate limit exceeded") == "rate_limit"
    assert classify_error("request timed out while connecting to API") == "timeout"
    assert classify_error("response schema is missing required fields") == "schema_error"
    assert classify_error("HTTP 401 unauthorized invalid API token") == "authentication"
