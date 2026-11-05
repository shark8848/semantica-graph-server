"""持久化层：存储实现（SQLite / Neo4j）与后端选择工厂。

缺省后端 = **Neo4j**（`GRAPH_ENGINE_STORE_BACKEND`，见 `graph_engine/config.py`）：
`create_store()` 按配置构造 `Neo4jGraphStore`；驱动缺失 / 连接失败时直接失败，
避免多进程（HTTP / gRPC / Celery）在同一部署里各自落到不同存储。

显式给 `db_path` 或 `GRAPH_ENGINE_STORE_BACKEND=sqlite` 时走 SQLite —— CLI `--db-path`
与既有测试/单机口径不变。
"""

from __future__ import annotations

from .neo4j_store import Neo4jGraphStore, neo4j_available
from .sqlite_store import SqliteGraphStore, create_store as create_sqlite_store

# 两种实现的公共类型别名（接口/语义一致，见 neo4j_store 模块注释）
GraphStore = SqliteGraphStore | Neo4jGraphStore

__all__ = ["GraphStore", "Neo4jGraphStore", "SqliteGraphStore", "create_store", "neo4j_available"]


def create_store(db_path: str | None = None) -> GraphStore:
    """构造存储：显式 `db_path` → SQLite；否则按 `GRAPH_ENGINE_STORE_BACKEND`（缺省 neo4j）。"""
    from ..config import Settings

    settings = Settings()
    backend = "" if db_path else (settings.store_backend or "").strip().lower()

    if db_path or backend in ("", "sqlite"):
        return create_sqlite_store(db_path)

    if backend != "neo4j":
        raise RuntimeError(
            f"未知存储后端 GRAPH_ENGINE_STORE_BACKEND={backend}；"
            "请设为 neo4j 或 sqlite"
        )

    if not neo4j_available():
        raise RuntimeError(
            "Neo4j 驱动不可用（pip install -r requirements-neo4j.txt 或 '.[neo4j]'）；"
            "显式使用 SQLite 请设 GRAPH_ENGINE_STORE_BACKEND=sqlite"
        )
    try:
        return Neo4jGraphStore(
            uri=settings.neo4j_uri,
            user=settings.neo4j_user,
            password=settings.neo4j_password,
            database=settings.neo4j_database,
        )
    except Exception as exc:  # 连接失败 / 认证失败 / 库名非法
        raise RuntimeError(
            f"Neo4j 不可达（{settings.neo4j_uri}）：{exc}；"
            "显式使用 SQLite 请设 GRAPH_ENGINE_STORE_BACKEND=sqlite"
        ) from exc
