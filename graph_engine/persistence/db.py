"""Small DB-API adapter shared by the SQLite/PostgreSQL/MySQL graph stores.

The store keeps one SQL implementation and uses ``?`` placeholders.  This
module translates them to ``%s`` for psycopg/PyMySQL and normalises row access
to ``row["column"]`` on all three backends.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable, Sequence
from urllib.parse import unquote, urlsplit


def dialect_from_url(url: str | None) -> str:
    value = (url or "").strip().lower()
    if not value:
        return ""
    scheme = value.split(":", 1)[0].split("+", 1)[0]
    return "postgresql" if scheme == "postgres" else scheme


def sqlite_path_from_url(url: str) -> str:
    value = url.split("://", 1)[1] if "://" in url else url
    if value in ("/:memory:", ":memory:"):
        return ":memory:"
    if value.startswith("//"):
        return value[1:]
    return value


def _to_pyformat(sql: str) -> str:
    return sql.replace("?", "%s")


def _split_statements(script: str) -> Iterable[str]:
    for statement in script.split(";"):
        statement = statement.strip()
        if statement:
            yield statement


class _Cursor:
    def __init__(self, cursor: Any) -> None:
        self._cursor = cursor

    def fetchone(self) -> Any:
        return self._cursor.fetchone()

    def fetchall(self) -> list[Any]:
        return list(self._cursor.fetchall())

    def __iter__(self):
        return iter(self._cursor)

    @property
    def rowcount(self) -> int:
        return int(getattr(self._cursor, "rowcount", -1))

    @property
    def lastrowid(self) -> Any:
        return getattr(self._cursor, "lastrowid", None)


class Connection:
    """Minimal connection wrapper exposing the sqlite3-style API used by stores."""

    def __init__(self, connection: Any, dialect: str) -> None:
        self._connection = connection
        self.dialect = dialect

    def execute(self, sql: str, params: Sequence[Any] = ()) -> _Cursor:
        if self.dialect == "sqlite":
            return _Cursor(self._connection.execute(sql, tuple(params)))
        cursor = self._connection.cursor()
        cursor.execute(_to_pyformat(sql), tuple(params))
        return _Cursor(cursor)

    def executescript(self, script: str) -> None:
        if self.dialect == "sqlite":
            self._connection.executescript(script)
            return
        for statement in _split_statements(script):
            self.execute(statement)

    def commit(self) -> None:
        self._connection.commit()

    def rollback(self) -> None:
        self._connection.rollback()

    def close(self) -> None:
        self._connection.close()


def _postgres_dsn(url: str) -> str:
    dsn = (url or "").strip()
    if dsn.startswith("postgres://"):
        return "postgresql://" + dsn[len("postgres://") :]
    if dsn.startswith("postgresql+"):
        return "postgresql://" + dsn.split("://", 1)[1]
    return dsn


def create_connection(
    *,
    backend: str = "sqlite",
    db_path: str | None = None,
    db_url: str | None = None,
) -> Connection:
    backend = (backend or "sqlite").strip().lower()
    if backend == "sqlite":
        path = db_path or (sqlite_path_from_url(db_url) if db_url else "data/engine.db")
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        return Connection(connection, "sqlite")

    if backend == "postgresql":
        import psycopg
        from psycopg.rows import dict_row

        dsn = _postgres_dsn(db_url or "")
        if not dsn.startswith("postgresql://"):
            raise ValueError("PostgreSQL backend requires GRAPH_ENGINE_DB_URL")
        return Connection(psycopg.connect(dsn, row_factory=dict_row), "postgresql")

    if backend == "mysql":
        import pymysql
        from pymysql.cursors import DictCursor

        if not db_url:
            raise ValueError("MySQL backend requires GRAPH_ENGINE_DB_URL")
        parts = urlsplit(db_url)
        connection = pymysql.connect(
            host=parts.hostname or "127.0.0.1",
            port=parts.port or 3306,
            user=unquote(parts.username or ""),
            password=unquote(parts.password or ""),
            database=parts.path.lstrip("/") or None,
            charset="utf8mb4",
            cursorclass=DictCursor,
            # 每次读后不残留事务快照：GET job 轮询需立即看到 worker 提交的终态。
            autocommit=True,
        )
        return Connection(connection, "mysql")

    raise ValueError(f"unsupported storage backend: {backend!r}")
