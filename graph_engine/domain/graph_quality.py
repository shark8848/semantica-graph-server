"""P3 图谱质量：跨文档一致性审计与 gold set 确定性评估（只读，不落库）。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .ids import normalize_name


_MAX_ITEMS_DEFAULT = 20


def _field(record: Any, snake: str, camel: str = "") -> Any:
    if isinstance(record, Mapping):
        if snake in record:
            return record.get(snake)
        return record.get(camel or snake)
    return getattr(record, snake, None)


def _name_key(value: Any) -> str:
    text = str(value or "").strip()
    return normalize_name(text) if text else ""


def _evidence(record: Any) -> list[dict[str, Any]]:
    value = _field(record, "evidence", "evidence")
    return [dict(item) for item in (value or []) if isinstance(item, Mapping)]


def _document_ids(record: Any) -> set[str]:
    documents = set()
    doc_id = str(_field(record, "doc_id", "docId") or "").strip()
    if doc_id:
        documents.add(doc_id)
    for item in _evidence(record):
        evidence_doc = str(item.get("docId") or "").strip()
        if evidence_doc:
            documents.add(evidence_doc)
    return documents


def _identity_keys(record: Any) -> set[str]:
    keys = {_name_key(_field(record, "name", "name"))}
    keys.update(_name_key(alias) for alias in (_field(record, "aliases", "aliases") or []))
    keys.discard("")
    return keys


def _entity_info(record: Any) -> dict[str, Any]:
    return {
        "entityId": str(_field(record, "entity_id", "entityId") or ""),
        "name": str(_field(record, "name", "name") or ""),
        "type": str(_field(record, "entity_type", "type") or ""),
    }


def _relation_info(record: Any) -> dict[str, Any]:
    return {
        "relationId": str(_field(record, "relation_id", "relationId") or ""),
        "sourceEntityId": str(_field(record, "source_entity_id", "sourceEntityId") or ""),
        "targetEntityId": str(_field(record, "target_entity_id", "targetEntityId") or ""),
        "type": str(_field(record, "relation_type", "type") or ""),
    }


def _limit(items: list[dict[str, Any]], max_items: int) -> tuple[list[dict[str, Any]], bool]:
    return items[:max_items], len(items) > max_items


def _prf(matched: int, actual: int, expected: int) -> tuple[float, float, float]:
    precision = matched / actual if actual else (1.0 if expected == 0 else 0.0)
    recall = matched / expected if expected else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)


def audit_cross_document_consistency(
    entities: list[Any],
    relations: list[Any],
    *,
    max_issues: int = 200,
) -> dict[str, Any]:
    """审计多文档身份一致性、来源覆盖与悬空端点；不合并、不修复。"""
    limit = max(int(max_issues or 200), 1)
    documents: set[str] = set()
    entity_infos = [_entity_info(item) for item in entities]
    relation_infos = [_relation_info(item) for item in relations]
    entity_by_id = {item["entityId"]: item for item in entity_infos if item["entityId"]}
    key_owners: dict[str, set[str]] = {}
    multi_document_entities: list[str] = []
    entities_without_document = 0
    for record, info in zip(entities, entity_infos):
        docs = _document_ids(record)
        documents.update(docs)
        if len(docs) > 1 and info["entityId"]:
            multi_document_entities.append(info["entityId"])
        if not docs:
            entities_without_document += 1
        for key in _identity_keys(record):
            if info["entityId"]:
                key_owners.setdefault(key, set()).add(info["entityId"])

    relations_without_document = 0
    multi_document_relations: list[str] = []
    for record, info in zip(relations, relation_infos):
        docs = _document_ids(record)
        documents.update(docs)
        if len(docs) > 1 and info["relationId"]:
            multi_document_relations.append(info["relationId"])
        if not docs:
            relations_without_document += 1

    issues: list[dict[str, Any]] = []
    duplicate_groups: dict[tuple[str, ...], set[str]] = {}
    for key, owners in key_owners.items():
        if len(owners) <= 1:
            continue
        ids = tuple(sorted(owners))
        duplicate_groups.setdefault(ids, set()).add(key)
    for ids, keys in sorted(duplicate_groups.items()):
        issues.append(
            {
                "code": "duplicate_identity",
                "severity": "error",
                "keys": sorted(keys),
                "entityIds": list(ids),
                "names": [entity_by_id.get(entity_id, {}).get("name", "") for entity_id in ids],
                "types": [entity_by_id.get(entity_id, {}).get("type", "") for entity_id in ids],
            }
        )

    for relation in relation_infos:
        missing = sorted(
            {
                endpoint
                for endpoint in (relation["sourceEntityId"], relation["targetEntityId"])
                if endpoint and endpoint not in entity_by_id
            }
        )
        if missing:
            issues.append(
                {
                    "code": "dangling_relation_endpoint",
                    "severity": "error",
                    "relationId": relation["relationId"],
                    "type": relation["type"],
                    "missingEntityIds": missing,
                }
            )

    issue_counts = {"duplicate_identity": len(duplicate_groups), "dangling_relation_endpoint": 0}
    issue_counts["dangling_relation_endpoint"] = sum(
        1 for item in issues if item["code"] == "dangling_relation_endpoint"
    )
    capped, truncated = _limit(issues, limit)
    entity_ids, entities_truncated = _limit(
        [{"entityId": item} for item in sorted(multi_document_entities)], limit
    )
    relation_ids, relations_truncated = _limit(
        [{"relationId": item} for item in sorted(multi_document_relations)], limit
    )
    return {
        "documentCount": len(documents),
        "entityCount": len(entity_infos),
        "relationCount": len(relation_infos),
        "multiDocumentEntities": len(multi_document_entities),
        "multiDocumentRelations": len(multi_document_relations),
        "crossDocumentEntityIds": [item["entityId"] for item in entity_ids],
        "crossDocumentRelationIds": [item["relationId"] for item in relation_ids],
        "entitiesWithoutDocument": entities_without_document,
        "relationsWithoutDocument": relations_without_document,
        "issueCounts": issue_counts,
        "issues": capped,
        "truncated": truncated or entities_truncated or relations_truncated,
        "consistent": not issues,
    }


def _gold_entity(item: Any) -> dict[str, Any]:
    if not isinstance(item, Mapping):
        return {"name": "", "aliases": [], "type": ""}
    aliases = [str(alias) for alias in (item.get("aliases") or []) if str(alias or "").strip()]
    return {
        "name": str(item.get("name") or item.get("entityName") or ""),
        "aliases": aliases,
        "type": str(item.get("type") or item.get("entityType") or ""),
    }


def _gold_relation(item: Any) -> dict[str, Any]:
    if not isinstance(item, Mapping):
        return {"source": "", "target": "", "type": ""}
    return {
        "source": str(item.get("source") or item.get("sourceName") or ""),
        "target": str(item.get("target") or item.get("targetName") or ""),
        "type": str(item.get("type") or item.get("relationType") or ""),
    }


def evaluate_gold_set(
    entities: list[Any],
    relations: list[Any],
    gold: dict[str, Any] | None,
    *,
    max_items: int = _MAX_ITEMS_DEFAULT,
) -> dict[str, Any]:
    """按规范名/别名一对一匹配实体，按端点身份 + 关系类型匹配边并给出 P/R/F1。"""
    limit = min(max(int(max_items or _MAX_ITEMS_DEFAULT), 1), 200)
    payload = dict(gold or {})
    gold_entities = [_gold_entity(item) for item in (payload.get("entities") or [])]
    gold_relations = [_gold_relation(item) for item in (payload.get("relations") or [])]
    entity_infos = [_entity_info(item) for item in entities]
    relation_infos = [_relation_info(item) for item in relations]
    entity_by_id = {item["entityId"]: item for item in entity_infos if item["entityId"]}

    identity_index: dict[str, set[str]] = {}
    for record, info in zip(entities, entity_infos):
        if not info["entityId"]:
            continue
        for key in _identity_keys(record):
            identity_index.setdefault(key, set()).add(info["entityId"])

    def candidates(name: str, aliases: list[str] | None = None) -> list[str]:
        keys = {_name_key(name), *(_name_key(alias) for alias in (aliases or []))}
        keys.discard("")
        return sorted({entity_id for key in keys for entity_id in identity_index.get(key, set())})

    used_entities: set[str] = set()
    missing_entities: list[dict[str, Any]] = []
    type_mismatches: list[dict[str, Any]] = []
    matched_entities = 0
    type_evaluated = 0
    type_correct = 0
    for gold_entity in gold_entities:
        options = [
            item
            for item in candidates(gold_entity["name"], gold_entity["aliases"])
            if item not in used_entities
        ]
        if not options:
            missing_entities.append({"name": gold_entity["name"], "type": gold_entity["type"]})
            continue
        entity_id = options[0]
        used_entities.add(entity_id)
        matched_entities += 1
        actual = entity_by_id.get(entity_id, {})
        expected_type = str(gold_entity["type"] or "").strip()
        actual_type = str(actual.get("type") or "").strip()
        if expected_type:
            type_evaluated += 1
            if expected_type.casefold() == actual_type.casefold():
                type_correct += 1
            else:
                type_mismatches.append(
                    {
                        "entityId": entity_id,
                        "name": str(actual.get("name") or gold_entity["name"]),
                        "expectedType": expected_type,
                        "actualType": actual_type,
                    }
                )

    extra_entities = [
        item for item in entity_infos if item["entityId"] and item["entityId"] not in used_entities
    ]
    entity_precision, entity_recall, entity_f1 = _prf(
        matched_entities, len(entity_infos), len(gold_entities)
    )

    actual_relation_keys = {
        (item["sourceEntityId"], item["targetEntityId"], item["type"]): item
        for item in relation_infos
    }
    used_relation_keys: set[tuple[str, str, str]] = set()
    missing_relations: list[dict[str, Any]] = []
    matched_relations = 0
    for gold_relation in gold_relations:
        source_ids = candidates(gold_relation["source"])
        target_ids = candidates(gold_relation["target"])
        match_key: tuple[str, str, str] | None = None
        if source_ids and target_ids:
            source_id, target_id = source_ids[0], target_ids[0]
            expected_type = str(gold_relation["type"] or "").strip()
            if expected_type:
                key = (source_id, target_id, expected_type)
                if key in actual_relation_keys and key not in used_relation_keys:
                    match_key = key
            else:
                match_key = next(
                    (
                        key
                        for key in sorted(actual_relation_keys)
                        if key[0] == source_id and key[1] == target_id and key not in used_relation_keys
                    ),
                    None,
                )
        if match_key is None:
            missing_relations.append(dict(gold_relation))
            continue
        used_relation_keys.add(match_key)
        matched_relations += 1

    extra_relations = [
        item for key, item in actual_relation_keys.items() if key not in used_relation_keys
    ]
    relation_precision, relation_recall, relation_f1 = _prf(
        matched_relations, len(relation_infos), len(gold_relations)
    )
    missing_entities_capped, missing_entities_truncated = _limit(missing_entities, limit)
    extra_entities_capped, extra_entities_truncated = _limit(extra_entities, limit)
    type_mismatches_capped, type_mismatches_truncated = _limit(type_mismatches, limit)
    missing_relations_capped, missing_relations_truncated = _limit(missing_relations, limit)
    extra_relations_capped, extra_relations_truncated = _limit(extra_relations, limit)
    return {
        "entity": {
            "expected": len(gold_entities),
            "actual": len(entity_infos),
            "matched": matched_entities,
            "precision": entity_precision,
            "recall": entity_recall,
            "f1": entity_f1,
            "typeEvaluated": type_evaluated,
            "typeCorrect": type_correct,
            "typeAccuracy": round(type_correct / type_evaluated, 4) if type_evaluated else 1.0,
        },
        "relation": {
            "expected": len(gold_relations),
            "actual": len(relation_infos),
            "actuallyMatched": matched_relations,
            "precision": relation_precision,
            "recall": relation_recall,
            "f1": relation_f1,
        },
        "missingEntities": missing_entities_capped,
        "extraEntities": extra_entities_capped,
        "typeMismatches": type_mismatches_capped,
        "missingRelations": missing_relations_capped,
        "extraRelations": extra_relations_capped,
        "truncated": any(
            (
                missing_entities_truncated,
                extra_entities_truncated,
                type_mismatches_truncated,
                missing_relations_truncated,
                extra_relations_truncated,
            )
        ),
    }


__all__ = ["audit_cross_document_consistency", "evaluate_gold_set"]
