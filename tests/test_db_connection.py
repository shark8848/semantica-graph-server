"""MySQL 长连接断线重连回归（不依赖真实 MySQL）。"""

from __future__ import annotations

import time

from graph_engine.persistence.db import Connection, _connection_lost


class _OperationalError(Exception):
    pass


class _FakeCursor:
    def __init__(self, conn: "_FakeMySQLConnection") -> None:
        self._conn = conn
        self._rows: list[dict] = []
        self.closed = False

    def execute(self, sql: str, params: tuple) -> None:
        self._conn.calls.append((sql, params))
        if self._conn.fail_next:
            self._conn.fail_next = False
            raise _OperationalError(2013, "Lost connection to MySQL server during query")
        self._rows = [{"ok": 1}]

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def close(self) -> None:
        self.closed = True


class _FakeMySQLConnection:
    def __init__(self, *, fail_next: bool = False, ping_error: bool = False) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self.ping_calls: list[bool] = []
        self.fail_next = fail_next
        self.ping_error = ping_error
        self.closed = False
        self.commits = 0

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self)

    def ping(self, reconnect: bool = False) -> None:
        self.ping_calls.append(reconnect)
        if self.ping_error:
            raise _OperationalError(2006, "MySQL server has gone away")

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True


def test_connection_lost_matches_pymysql_lost_connection_errors():
    assert _connection_lost(
        _OperationalError(2013, "Lost connection to MySQL server during query")
    )
    assert _connection_lost(_OperationalError(2006, "MySQL server has gone away"))
    assert not _connection_lost(_OperationalError(1062, "Duplicate entry"))


def test_mysql_query_reconnects_and_retries_once_after_connection_loss():
    first = _FakeMySQLConnection(fail_next=True)
    second = _FakeMySQLConnection()
    reconnects = 0

    def factory() -> _FakeMySQLConnection:
        nonlocal reconnects
        reconnects += 1
        return second

    connection = Connection(first, "mysql", reconnect=factory)
    cursor = connection.execute("SELECT ?", ("value",))

    assert reconnects == 1
    assert first.closed is True
    assert cursor.fetchone() == {"ok": 1}
    assert second.calls == [("SELECT %s", ("value",))]


def test_mysql_idle_ping_uses_reconnect_before_next_query():
    raw = _FakeMySQLConnection()
    connection = Connection(raw, "mysql", reconnect=lambda: _FakeMySQLConnection())
    connection._last_used = time.monotonic() - 120

    connection.execute("SELECT 1")

    assert raw.ping_calls == [True]
    assert raw.calls == [("SELECT 1", ())]


def test_mysql_idle_ping_failure_rebuilds_connection_before_query():
    first = _FakeMySQLConnection(ping_error=True)
    second = _FakeMySQLConnection()
    connection = Connection(first, "mysql", reconnect=lambda: second)
    connection._last_used = time.monotonic() - 120

    connection.execute("SELECT 1")

    assert first.closed is True
    assert second.calls == [("SELECT 1", ())]
