"""持久化层：存储实现（SQLite / PostgreSQL / MySQL / Neo4j）与后端选择工厂。

缺省后端 = **Neo4j**（`GRAPH_ENGINE_STORE_BACKEND`，见 `graph_engine/config.py`）：
`create_store()` 按配置构造 `Neo4jGraphStore`；驱动缺失 / 连接失败时直接失败，
避免多进程（HTTP / gRPC / Celery）在同一部署里各自落到不同存储。

显式给 `db_path` 或 `GRAPH_ENGINE_STORE_BACKEND=sqlite` 时走 SQLite；设
`GRAPH_ENGINE_STORE_BACKEND=postgresql|mysql` + `GRAPH_ENGINE_DB_URL`（或不设后端、只设
DB_URL）时走对应 SQL 后端。CLI `--db-path` 与既有测试/单机口径不变。
"""

from __future__ import annotations

from .neo4j_store import Neo4jGraphStore, neo4j_available
from .sqlite_store import SqlGraphStore, SqliteGraphStore, create_store as create_sql_store

# 两种实现的公共类型别名（接口/语义一致，见 neo4j_store 模块注释）
GraphStore = SqlGraphStore | Neo4jGraphStore

__all__ = [
    "GraphStore",
    "Neo4jGraphStore",
    "SqlGraphStore",
    "SqliteGraphStore",
    "create_store",
    "neo4j_available",
]


def create_store(db_path: str | None = None) -> GraphStore:
    """构造存储：显式 `db_path` → SQLite；否则按后端配置（缺省 neo4j）。"""
    from ..config import Settings

    settings = Settings()
    if db_path:
        return create_sql_store(db_path)

    backend = settings.resolved_store_backend
    if backend in ("sqlite", "postgresql", "mysql"):
        return create_sql_store(db_url=settings.db_url or None, backend=backend)

    if backend != "neo4j":
        raise RuntimeError(
            f"未知存储后端 GRAPH_ENGINE_STORE_BACKEND={backend}；"
            "请设为 neo4j / sqlite / postgresql / mysql"
        )

    if not neo4j_available():
        raise RuntimeError(
            "Neo4j 驱动不可用（pip install -r requirements-neo4j.txt 或 '.[neo4j]'）；"
            "使用 SQL 后端请设 GRAPH_ENGINE_STORE_BACKEND=sqlite|postgresql|mysql"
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
            "使用 SQL 后端请设 GRAPH_ENGINE_STORE_BACKEND=sqlite|postgresql|mysql"
        ) from exc
