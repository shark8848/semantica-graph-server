"""增量合并适配：规则来自 ``ikc_sdk.core.graph_merge``，本地只转换记录类型。"""

from __future__ import annotations

from ikc_sdk.core.graph_merge import (
    merge_entity_records,
    merge_graph_evidence,
    merge_relation_records,
)

from .models import EntityRecord, RelationRecord


def merge_entity(existing: EntityRecord | None, incoming: EntityRecord) -> EntityRecord:
    merged = merge_entity_records(
        existing.to_dict() if existing is not None else None,
        incoming.to_dict(),
    )
    return EntityRecord.from_dict(merged)


def merge_relation(existing: RelationRecord | None, incoming: RelationRecord) -> RelationRecord:
    merged = merge_relation_records(
        existing.to_dict() if existing is not None else None,
        incoming.to_dict(),
    )
    return RelationRecord.from_dict(merged)


__all__ = ["merge_entity", "merge_graph_evidence", "merge_relation"]
