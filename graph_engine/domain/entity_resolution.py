"""P1 确定性实体归一：显式别名合并、类型冲突消解与既有身份复用。"""

from __future__ import annotations

import json
from typing import Any

from .ids import entity_id, normalize_name


def _name_key(value: Any) -> str:
    text = str(value or "").strip()
    return normalize_name(text) if text else ""


def _identity_keys(item: dict[str, Any]) -> set[str]:
    keys = {_name_key(item.get("name"))}
    keys.update(_name_key(alias) for alias in item.get("aliases") or [])
    keys.discard("")
    return keys


def _specific_type(value: Any) -> bool:
    entity_type = str(value or "").strip().casefold()
    return bool(entity_type and entity_type not in {"concept", "unknown"})


def _confidence(item: dict[str, Any]) -> float:
    try:
        return float(item.get("confidence") or 1.0)
    except (TypeError, ValueError):
        return 1.0


def _dedupe_values(values: list[Any]) -> list[Any]:
    output: list[Any] = []
    seen: set[str] = set()
    for value in values:
        key = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        output.append(value)
    return output


def _merge_cluster(cluster: list[dict[str, Any]]) -> tuple[dict[str, Any], int]:
    representative_index = max(
        range(len(cluster)),
        key=lambda index: (
            _specific_type(cluster[index].get("type")),
            _confidence(cluster[index]),
            -index,
        ),
    )
    representative = cluster[representative_index]
    canonical_name = str(representative.get("name") or "").strip()
    canonical_key = _name_key(canonical_name)
    merged = dict(representative)
    merged["name"] = canonical_name
    merged["type"] = str(representative.get("type") or "concept").strip() or "concept"
    merged["confidence"] = max(_confidence(item) for item in cluster)

    aliases: list[str] = []
    seen_aliases: set[str] = set()
    evidence: list[Any] = []
    properties: dict[str, Any] = {}
    for item in cluster:
        for candidate in [str(item.get("name") or "").strip(), *(item.get("aliases") or [])]:
            key = _name_key(candidate)
            if not key or key == canonical_key or key in seen_aliases:
                continue
            seen_aliases.add(key)
            aliases.append(candidate)
        evidence.extend(item.get("evidence") or [])
        for key, value in dict(item.get("properties") or {}).items():
            properties.setdefault(key, value)
    for key, value in dict(representative.get("properties") or {}).items():
        properties[key] = value

    if aliases:
        merged["aliases"] = aliases
    else:
        merged.pop("aliases", None)
    if evidence:
        merged["evidence"] = _dedupe_values(evidence)
    if properties:
        merged["properties"] = properties
    if not str(merged.get("docId") or "").strip():
        merged["docId"] = next(
            (str(item.get("docId") or "") for item in cluster if str(item.get("docId") or "")),
            "",
        )

    declared_types = {
        str(item.get("type") or "").strip()
        for item in cluster
        if str(item.get("type") or "").strip()
    }
    return merged, max(0, len(declared_types) - 1)


def resolve_entity_candidates(
    entities: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """按规范名/显式别名合并候选；不做模糊匹配或向量聚类。"""
    items = [dict(item) for item in entities or [] if isinstance(item, dict)]
    parent = list(range(len(items)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    key_owner: dict[str, int] = {}
    for index, item in enumerate(items):
        for key in _identity_keys(item):
            if key in key_owner:
                union(key_owner[key], index)
            else:
                key_owner[key] = index

    clusters: dict[int, list[dict[str, Any]]] = {}
    order: list[int] = []
    for index, item in enumerate(items):
        root = find(index)
        if root not in clusters:
            clusters[root] = []
            order.append(root)
        clusters[root].append(item)

    output: list[dict[str, Any]] = []
    type_conflicts = 0
    for root in order:
        merged, conflicts = _merge_cluster(clusters[root])
        output.append(merged)
        type_conflicts += conflicts
    return output, {"merged": len(items) - len(output), "typeConflicts": type_conflicts}


def reuse_existing_identities(
    entities: list[dict[str, Any]],
    existing_entities: list[dict[str, Any]],
    *,
    graph_id_value: str,
) -> tuple[list[dict[str, Any]], dict[str, str], dict[str, int]]:
    """把同一图谱中已存在的规范名/别名身份复用到新记录，避免类型漂移产孪生节点。"""
    output: list[dict[str, Any]] = []
    id_map: dict[str, str] = {}
    stats = {"reused": 0, "typeChanges": 0}
    existing = [dict(item) for item in existing_entities or [] if isinstance(item, dict)]

    for item in entities or []:
        if not isinstance(item, dict):
            continue
        current = dict(item)
        if str(current.get("entityId") or "").strip():
            output.append(current)
            continue

        keys = _identity_keys(current)
        name_key = _name_key(current.get("name"))
        exact = [candidate for candidate in existing if _name_key(candidate.get("name")) == name_key]
        matches = exact or [
            candidate for candidate in existing if keys & _identity_keys(candidate)
        ]
        if len(matches) > 1:
            current_type = str(current.get("type") or "")
            same_type = [
                candidate
                for candidate in matches
                if str(candidate.get("type") or "") == current_type
            ]
            if len(same_type) == 1:
                matches = same_type
            else:
                matches = []
        if not matches:
            output.append(current)
            continue

        match = matches[0]
        current_type = str(current.get("type") or "concept").strip() or "concept"
        existing_type = str(match.get("type") or "concept").strip() or "concept"
        chosen_type = (
            current_type
            if _specific_type(current_type) or not _specific_type(existing_type)
            else existing_type
        )
        canonical_name = str(match.get("name") or current.get("name") or "").strip()
        canonical_key = _name_key(canonical_name)
        aliases = list(dict.fromkeys([*(match.get("aliases") or []), *(current.get("aliases") or [])]))
        for candidate in (str(current.get("name") or "").strip(), *aliases):
            key = _name_key(candidate)
            if key and key != canonical_key and candidate not in aliases:
                aliases.append(candidate)

        derived_id = entity_id(graph_id_value, current_type, normalize_name(str(current.get("name") or "")))
        existing_id = str(match.get("entityId") or "").strip()
        id_map[derived_id] = existing_id
        current["entityId"] = existing_id
        current["name"] = canonical_name
        current["type"] = chosen_type
        current["aliases"] = [alias for alias in aliases if _name_key(alias) != canonical_key]
        stats["reused"] += 1
        if chosen_type != existing_type:
            stats["typeChanges"] += 1
        output.append(current)

    return output, id_map, stats


__all__ = ["resolve_entity_candidates", "reuse_existing_identities"]
