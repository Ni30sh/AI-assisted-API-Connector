import os
from pathlib import Path

from fastapi import FastAPI, HTTPException

from app.database import RecordStore
from app.mapping import MappingServiceUnavailable, MappingSuggester
from app.models import SyncRequest, SyncResponse
from app.sync import ConnectorSyncService, SyncFailure


def create_app(sync_service: ConnectorSyncService | None = None) -> FastAPI:
    if sync_service is None:
        database_path = Path(os.getenv("DATABASE_PATH", "connector.db"))
        sync_service = ConnectorSyncService(
            store=RecordStore(database_path),
            mapping_suggester=MappingSuggester(),
        )

    application = FastAPI(title="AI-assisted API Connector", version="1.0.0")

    @application.post("/connectors/sync", response_model=SyncResponse)
    async def sync_connector(request: SyncRequest) -> SyncResponse:
        try:
            return SyncResponse.model_validate(await sync_service.sync(request))
        except SyncFailure as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail={"error_category": exc.category, "message": str(exc)},
            ) from exc
        except MappingServiceUnavailable as exc:
            raise HTTPException(
                status_code=503,
                detail={"error_category": "schema_error", "message": str(exc)},
            ) from exc

    return application


app = create_app()
