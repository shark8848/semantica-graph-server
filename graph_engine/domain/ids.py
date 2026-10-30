"""稳定 ID 派生：直接复用 ``ikc_sdk.core.graph_ids`` 的跨仓单一来源。"""

from __future__ import annotations

from ikc_sdk.core.graph_ids import (
    entity_id_for,
    graph_id_for,
    normalize_name,
    relation_id_for,
)

# 兼容引擎既有调用名；算法本身只在 ikc-sdk-lib 维护。
graph_id = graph_id_for
entity_id = entity_id_for
relation_id = relation_id_for

__all__ = ["entity_id", "graph_id", "normalize_name", "relation_id"]
