"""Where the app-state snapshot lives.

* ``FileBackend`` — a JSON file (default, ``NEXORA_STATE_FILE``).
* ``PostgresBackend`` — one ``jsonb`` row in Postgres (``NEXORA_DATABASE_URL``), e.g. a
  Supabase database. Use it on hosts with ephemeral disks (Fly.io, Railway, Render…) so tasks,
  chats and settings survive redeploys. Requires ``psycopg`` (``pip install "psycopg[binary]"``).

Both store the same document, so you can move between them by copying the JSON.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol


class StateBackend(Protocol):
    name: str

    def read(self) -> dict[str, Any] | None: ...

    def write(self, data: dict[str, Any]) -> None: ...


class FileBackend:
    name = "file"

    def __init__(self, path: str) -> None:
        self.path = Path(path)

    def read(self) -> dict[str, Any] | None:
        if not self.path.exists():
            return None
        try:
            return json.loads(self.path.read_text())
        except (OSError, json.JSONDecodeError):
            return None  # corrupt snapshot: fall back to seed

    def write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        tmp.replace(self.path)


class PostgresBackend:
    name = "postgres"
    DDL = "create table if not exists nexora_state (id text primary key, data jsonb not null, updated_at timestamptz not null default now())"

    def __init__(self, dsn: str, key: str = "default") -> None:
        try:
            import psycopg  # noqa: PLC0415 — optional dependency
        except ImportError as e:  # pragma: no cover - depends on deployment
            raise RuntimeError('NEXORA_DATABASE_URL is set but psycopg is not installed: pip install "psycopg[binary]"') from e
        self._psycopg = psycopg
        self.dsn = dsn
        self.key = key
        with psycopg.connect(dsn) as conn:
            conn.execute(self.DDL)

    def read(self) -> dict[str, Any] | None:
        with self._psycopg.connect(self.dsn) as conn:
            row = conn.execute("select data from nexora_state where id = %s", (self.key,)).fetchone()
        if not row:
            return None
        return row[0] if isinstance(row[0], dict) else json.loads(row[0])

    def write(self, data: dict[str, Any]) -> None:
        with self._psycopg.connect(self.dsn) as conn:
            conn.execute(
                "insert into nexora_state (id, data, updated_at) values (%s, %s::jsonb, now()) "
                "on conflict (id) do update set data = excluded.data, updated_at = now()",
                (self.key, json.dumps(data)),
            )


def make_backend(database_url: str, state_file: str) -> StateBackend | None:
    if database_url:
        return PostgresBackend(database_url)
    if state_file:
        return FileBackend(state_file)
    return None
