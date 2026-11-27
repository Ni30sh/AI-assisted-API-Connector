import json
import sqlite3
from pathlib import Path

from app.models import StandardRecord


class RecordStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS synced_records (
                    source TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    synced_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (source, external_id)
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def insert_records(self, source: str, records: list[StandardRecord]) -> int:
        inserted = 0
        with self._connect() as connection:
            for record in records:
                cursor = connection.execute(
                    """
                    INSERT INTO synced_records (source, external_id, record_json)
                    VALUES (?, ?, ?)
                    ON CONFLICT(source, external_id) DO NOTHING
                    """,
                    (source, record.id, json.dumps(record.model_dump())),
                )
                inserted += cursor.rowcount
        return inserted

    def count_records(self, source: str) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM synced_records WHERE source = ?",
                (source,),
            ).fetchone()
        return int(row["count"])
