import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from backend.config import settings


def _connect() -> sqlite3.Connection:
    path = Path(settings.database_path)
    if path.parent != Path("."):
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), check_same_thread=False)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS generations (
                id TEXT PRIMARY KEY,
                remote_id TEXT NOT NULL,
                prompt TEXT NOT NULL,
                mode TEXT NOT NULL,
                status TEXT NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                video_url TEXT,
                error TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        # Additive migrations keep existing user databases intact.
        existing = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(generations)").fetchall()
        }
        migrations = {
            "model_profile": "TEXT NOT NULL DEFAULT 'high_quality'",
            "aspect_ratio": "TEXT NOT NULL DEFAULT '16:9'",
            "resolution": "TEXT NOT NULL DEFAULT '720p'",
            "duration_seconds": "INTEGER NOT NULL DEFAULT 5",
            "updated_at": "TEXT",
        }
        for column, definition in migrations.items():
            if column not in existing:
                connection.execute(
                    f"ALTER TABLE generations ADD COLUMN {column} {definition}"
                )
        connection.execute(
            "UPDATE generations SET updated_at = COALESCE(updated_at, created_at)"
        )


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    connection = _connect()
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()
