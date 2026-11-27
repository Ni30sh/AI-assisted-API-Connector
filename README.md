# AI-Assisted API Connector

<p align="center">
  <strong>A lightweight FastAPI service for syncing external APIs into SQLite with AI-powered field mapping.</strong>
</p>

<p align="center">
  <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white"></a>
  <a href="https://fastapi.tiangolo.com/"><img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white"></a>
  <a href="https://www.sqlite.org/"><img alt="SQLite" src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white"></a>
  <a href="https://www.pydantic.dev/"><img alt="Pydantic" src="https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white"></a>
</p>

## Overview

**AI-Assisted API Connector** fetches records from paginated JSON APIs, maps source fields to a standardized contact schema with an OpenAI-compatible language model, validates records, and persists only new records in SQLite.

It also includes a local machine-learning classifier for categorizing connector failures such as authentication, rate-limit, timeout, and schema errors.

## Features

- Paginated JSON response support
- Bearer, basic, and API-key authentication
- AI-assisted source-to-target field mapping
- Pydantic schema validation
- SQLite duplicate prevention
- Same-origin pagination protection
- Automatic connector error classification
- Interactive Swagger and ReDoc documentation
- Configurable OpenAI-compatible LLM providers

## Supported Pagination Formats

The connector accepts:

- A top-level JSON array
- An object containing `items`, `results`, `records`, or `data`
- An optional `next` URL
- An optional `next_page` value
- An optional `has_more` boolean

Cross-origin pagination links are rejected. Pagination is limited to 1,000 pages by default.

## Getting Started

### Prerequisites

- Python 3.11 or later
- An OpenAI-compatible API key
- `pip` or a virtual-environment manager

### Installation

```bash
git clone https://github.com/Ni30sh/AI-assisted-API-Connector.git
cd AI-assisted-API-Connector

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### Configuration

Set the required and optional environment variables:

| Variable | Required | Default | Description |
| --- | :---: | --- | --- |
| `LLM_API_KEY` | Yes | None | API key for the LLM provider |
| `LLM_MODEL` | No | `gpt-4o-mini` | Model used for field mapping |
| `LLM_BASE_URL` | No | `https://api.openai.com/v1` | OpenAI-compatible chat-completions endpoint |
| `DATABASE_PATH` | No | `connector.db` | SQLite database location |

```bash
export LLM_API_KEY="your-provider-api-key"
export LLM_MODEL="gpt-4o-mini"
export LLM_BASE_URL="https://api.openai.com/v1"
export DATABASE_PATH="./connector.db"
```

> Never commit real API keys or credentials to source control.

### Run the Service

```bash
uvicorn app.main:app --reload
```

The API will be available at:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- OpenAPI schema: <http://127.0.0.1:8000/openapi.json>

## API Usage

### Sync Connector Records

```http
POST /connectors/sync
Content-Type: application/json
```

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

Example request:

```bash
curl -X POST "http://127.0.0.1:8000/connectors/sync" \
  -H "Content-Type: application/json" \
  -d '{
    "source": "sample_crm",
    "source_api_url": "https://api.example.test/contacts",
    "auth": {
      "scheme": "bearer",
      "token": "source-api-token"
    }
  }'
```

### Successful Response

```json
{
  "source": "sample_crm",
  "records_synced": 25,
  "mapping_status": "validated",
  "error_category": null,
  "sync_status": "success"
}
```

## Authentication Options

### Bearer Token

```json
{
  "scheme": "bearer",
  "token": "source-api-token"
}
```

### API Key in a Header

```json
{
  "scheme": "api_key",
  "token": "source-api-token",
  "api_key_name": "X-API-Key",
  "api_key_in": "header"
}
```

### API Key in a Query Parameter

```json
{
  "scheme": "api_key",
  "token": "source-api-token",
  "api_key_name": "api_key",
  "api_key_in": "query"
}
```

### Basic Authentication

```json
{
  "scheme": "basic",
  "username": "api-user",
  "password": "api-password"
}
```

## Error Categories

| Category | Meaning |
| --- | --- |
| `authentication` | Credentials are missing or rejected |
| `rate_limit` | The source API returned HTTP 429 |
| `timeout` | The source request exceeded its timeout |
| `schema_error` | JSON, field mapping, or record validation failed |

## How It Works

1. The service receives a source name, API URL, and optional authentication configuration.
2. HTTPX fetches all permitted pages while preserving source credentials and origin boundaries.
3. Source fields are submitted to an OpenAI-compatible model.
4. Pydantic validates the AI-generated mapping and standardized record data.
5. SQLite stores only records with a new `(source, external_id)` pair.
6. Connector failures are classified by a local TF-IDF and logistic-regression pipeline.

## Project Structure

```text
.
├── app/
│   ├── classifier.py  # Connector error classification
│   ├── database.py    # SQLite persistence
│   ├── main.py        # FastAPI application and routes
│   ├── mapping.py     # LLM mapping integration
│   ├── models.py      # Pydantic request and response models
│   └── sync.py        # Pagination and sync orchestration
├── tests/
│   └── test_sync.py
├── requirements.txt
└── README.md
```

## Testing

Run the complete test suite:

```bash
python -m pytest -q
```

Run a direct smoke test:

```bash
curl http://127.0.0.1:8000/docs
```

## Security

- Use environment variables for credentials.
- Do not commit `.env` files or database files.
- Restrict source API permissions where possible.
- Review API responses before exposing synchronization endpoints publicly.
- The connector rejects pagination links that leave the source API origin.

## Contributing

Contributions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Add or update tests.
4. Open a pull request.
