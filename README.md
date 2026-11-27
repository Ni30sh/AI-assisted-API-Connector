# AI-assisted API Connector

A small FastAPI service that fetches paginated JSON records, asks an
OpenAI-compatible LLM to map source fields to a standard contact schema,
validates that mapping with Pydantic, and stores newly synced records in SQLite.
A local TF-IDF and Logistic Regression pipeline classifies connector errors.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export LLM_API_KEY="your-provider-api-key" in mapping line 18
# Optional: LLM_MODEL=gpt-4o-mini, LLM_BASE_URL=https://api.openai.com/v1
# Optional: DATABASE_PATH=./connector.db
uvicorn app.main:app --reload
```

The LLM key is required for mapping suggestions. `LLM_BASE_URL` should be the
base URL of an OpenAI-compatible chat-completions API. The service does not
provide a silent rule-based fallback if the LLM is unavailable.

## Sync endpoint

`POST /connectors/sync` accepts a source identifier, an HTTP(S) source URL, and
optional authentication. Authentication can be bearer token, basic auth, or an
API key in a header or query parameter.

```json
{
  "source": "sample_crm",
  "source_api_url": "https://api.example.test/contacts",
  "auth": {
    "scheme": "bearer",
    "token": "source-api-token"
  }
}
```

The paginator accepts a JSON array, or an object containing `items`, `results`,
`records`, or `data` as an array. It follows same-origin `next` URLs and supports
`next_page` or `has_more` page metadata. Requests are bounded to 1,000 pages.
Cross-origin pagination links are rejected so source credentials are not sent
to another host.

The LLM maps source fields to `id`, `name`, `email`, `company`, and `created_at`.
`id` and `name` are required; optional target fields can be left unmapped. The
mapping is validated against source fields and each record is validated before
storage. SQLite enforces uniqueness by `(source, external_id)`, and
`records_synced` counts only newly inserted records. Errors return an HTTP error
with an `error_category` of `authentication`, `rate_limit`, `timeout`, or
`schema_error`.

Successful responses have this shape:

```json
{
  "source": "sample_crm",
  "records_synced": 25,
  "mapping_status": "validated",
  "error_category": null,
  "sync_status": "success"
}
```

## Architecture

- `app/main.py` defines the FastAPI route and error responses.
- `app/sync.py` fetches pages with HTTPX and transforms records.
- `app/mapping.py` calls the configured LLM and parses its JSON with Pydantic.
- `app/models.py` defines request, mapping, target-record, and response schemas.
- `app/database.py` persists records in SQLite with a unique source/ID key.
- `app/classifier.py` trains a compact TF-IDF + Logistic Regression classifier
  from labeled connector-error examples at import time.

Run the test suite with:

```bash
pytest -q
```
