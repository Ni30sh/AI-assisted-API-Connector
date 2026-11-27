import json
import os

import httpx

from app.models import MappingSuggestion


class MappingServiceUnavailable(Exception):
    pass


class MappingSuggester:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ):
        self.api_key = api_key if api_key is not None else os.getenv("LLM_API_KEY")
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.base_url = (
            base_url or os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        ).rstrip("/")

    async def suggest(self, source_fields: set[str]) -> MappingSuggestion:
        if not self.api_key:
            raise MappingServiceUnavailable(
                "LLM_API_KEY is required to suggest source-to-target mappings"
            )

        target_fields = {
            "id": "unique record identifier (required)",
            "name": "person, account, or record name (required)",
            "email": "email address",
            "company": "company or organization",
            "created_at": "record creation timestamp",
        }
        prompt = (
            "Map source JSON fields to the target schema. Return only a JSON object "
            'with keys "id", "name", "email", "company", and "created_at"; each '
            "value must be a source field name or null. Required fields id and name "
            "must map to source fields. Do not invent fields.\n"
            f"Source fields: {json.dumps(sorted(source_fields))}\n"
            f"Target schema: {json.dumps(target_fields)}"
        )
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model,
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                suggestion = MappingSuggestion.model_validate_json(content)
                return suggestion.validate_source_fields(source_fields)
        except (httpx.HTTPError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise MappingServiceUnavailable(f"LLM mapping request failed: {exc}") from exc
        except ValueError as exc:
            raise MappingServiceUnavailable(f"LLM returned an invalid mapping: {exc}") from exc
