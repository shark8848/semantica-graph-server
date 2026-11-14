"""规则关系抽取：同句共现候选 → **已决策关系记录**（默认路径不依赖 LLM、不联网）。

分层（同 `core_writeback`）：*抽什么*在引擎，*怎么落地*在 core。本模块产出的是已决策记录——
端点用 `domain.ids` 的实体稳定 ID（与 `build_from_records` 同一派生规则），类型受
`graphSchema.relationTypes` 约束，证据带 `docId` + 原文片段，因此 core 侧可直接 upsert，
不重做抽取。

口径（最小实现，全部可解释）：

1. 切句：按中英文句读 ``。！？；!?;``、换行与西文 ``". "`` 切分；
2. 定位：只让**能在原文中定位**的实体参与（文档标题等不在正文的实体不产关系）；
3. 关系对：同一句内共现的实体两两成对，按**无序对去重**（一对一条边）；方向取原文中
   先出现者为 source（同位置按实体 ID 排序定序，保证确定性）；
4. 类型：schema 声明了端点约束时按 `sourceTypes/targetTypes` 匹配，匹配不到不落边；
   仅当全部 relationTypes 都未声明端点时才按名称 related/关联 或首个声明类型兜底；
5. 置信度：两端实体置信度**取小**；`properties` 记 `cooccurrence`（该对共现次数）与
   `methods`（抽取方法清单）。

``llm=True``（即 `GRAPH_ENGINE_LLM_ENHANCE`）且 semantica 可用时，再叠加
`RelationExtractor(method="cooccurrence")` 的候选，与规则结果按同一无序对合并（置信度取大、
方法并入）。**任何失败/不可用一律确定降级为规则结果**：不抛错、不联网、不引入新依赖。
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Callable

from ..domain.ids import entity_id, normalize_name

logger = logging.getLogger("graph_engine.relations")

#: 句读切分：中英文句读 + 换行 + 西文句点后空白
_SENTENCE_SPLIT = re.compile(r"[。！？；!?;\n]+|\.\s+")
#: 段落切分：空行；仅用于「类型唯一可判定」的关系兜底
_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n+")
#: 证据片段截断长度（core 只作展示，不解析）
_SNIPPET_LIMIT = 200
#: 未声明 relationTypes 时的缺省关系类型（与 core/SDK 缺省口径一致）
DEFAULT_RELATION_TYPE = "related_to"
#: 共现弱边置信度折减：共现只表示「可能相关」，不等于文本明示的语义关系
_WEAK_CONFIDENCE_FACTOR = 0.45
#: 开放 schema 的 LLM 关系证据因子：关系由模型判定，保留少量不确定性
_LLM_EVIDENCE_FACTOR = 0.95
#: semantica 关系抽取方法（守卫式增强，默认关闭）
_SEMANTICA_METHOD = "cooccurrence"


def relation_type_for(schema: dict[str, Any] | None) -> str:
    """无端点约束时的关系类型兜底：优先 related/关联，其次首个声明类型。"""
    declared = [
        str(item.get("type", "")).strip()
        for item in (schema or {}).get("relationTypes") or []
        if isinstance(item, dict)
    ]
    declared = [item for item in declared if item]
    if not declared:
        return DEFAULT_RELATION_TYPE
    for item in declared:
        if "related" in item.lower() or "关联" in item:
            return item
    return declared[0]


def _declared_relation_specs(schema: dict[str, Any] | None) -> list[dict[str, Any]]:
    return [
        item
        for item in (schema or {}).get("relationTypes") or []
        if isinstance(item, dict) and str(item.get("type") or "").strip()
    ]


def _relation_endpoints(spec: dict[str, Any]) -> tuple[set[str], set[str]]:
    return (
        {str(item).strip() for item in spec.get("sourceTypes") or [] if str(item).strip()},
        {str(item).strip() for item in spec.get("targetTypes") or [] if str(item).strip()},
    )


def _endpoints_match(spec: dict[str, Any], source_type: str, target_type: str) -> bool:
    sources, targets = _relation_endpoints(spec)
    return (not sources or source_type in sources) and (not targets or target_type in targets)


def _relation_for_pair(
    schema: dict[str, Any] | None,
    source_type: str,
    target_type: str,
    preferred: str = "",
) -> tuple[str, bool] | None:
    """按端点类型选择关系；无合法约束关系时返回 None。

    返回 ``(relation_type, swapped)``；``swapped=True`` 表示需要反转端点方向。
    未声明端点约束时保留既有 relation_type_for 口径。
    """
    specs = _declared_relation_specs(schema)
    if not specs:
        return (preferred or DEFAULT_RELATION_TYPE, False)
    constrained = [spec for spec in specs if any(_relation_endpoints(spec))]
    if not constrained:
        if preferred and preferred in {str(item["type"]) for item in specs}:
            return preferred, False
        return relation_type_for(schema), False

    if preferred:
        match = next(
            (
                spec
                for spec in constrained
                if str(spec["type"]) == preferred
                and _endpoints_match(spec, source_type, target_type)
            ),
            None,
        )
        if match is not None:
            return str(match["type"]), False
    for spec in constrained:
        if _endpoints_match(spec, source_type, target_type):
            return str(spec["type"]), False
    for spec in constrained:
        if _endpoints_match(spec, target_type, source_type):
            return str(spec["type"]), True
    unconstrained = [
        spec for spec in specs if not any(_relation_endpoints(spec))
    ]
    if unconstrained:
        return str(unconstrained[0]["type"]), False
    return None


def _confidence(item: dict[str, Any]) -> float:
    try:
        return float(item.get("confidence"))
    except (TypeError, ValueError):
        return 1.0


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_SPLIT.split(text or "") if part.strip()]


def _span_key(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _open_relation_evidence(
    item: dict[str, Any], text: str, source_names: list[str], target_names: list[str]
) -> str:
    """开放 schema 的关系证据：片段必须在原文中且同时包含两端名称。"""
    raw = item.get("evidence")
    snippets = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
    text_key = _span_key(text)
    source_keys = {_span_key(name) for name in source_names}
    target_keys = {_span_key(name) for name in target_names}
    source_keys.discard("")
    target_keys.discard("")
    for snippet in snippets:
        if isinstance(snippet, dict):
            snippet = snippet.get("snippet") or snippet.get("quote") or snippet.get("text")
        snippet_key = _span_key(snippet)
        if (
            snippet_key
            and snippet_key in text_key
            and any(key in snippet_key for key in source_keys)
            and any(key in snippet_key for key in target_keys)
        ):
            return str(snippet).strip()
    return ""


def _paragraphs(text: str) -> list[str]:
    return [part.strip() for part in _PARAGRAPH_SPLIT.split(text or "") if part.strip()]


def _unambiguous_relation_choice(
    schema: dict[str, Any] | None, source_type: str, target_type: str
) -> tuple[str, bool] | None:
    """仅当端点类型只命中一条声明关系时返回；多候选视为不确定。"""
    matches: set[tuple[str, bool]] = set()
    for spec in _declared_relation_specs(schema):
        sources, targets = _relation_endpoints(spec)
        if not sources and not targets:
            continue
        relation_type = str(spec.get("type") or "").strip()
        if not relation_type:
            continue
        if _endpoints_match(spec, source_type, target_type):
            matches.add((relation_type, False))
        elif _endpoints_match(spec, target_type, source_type):
            matches.add((relation_type, True))
    if len(matches) != 1:
        return None
    return next(iter(matches))


def _schema_paragraph_pairs(
    text: str,
    located: list[dict[str, Any]],
    *,
    schema: dict[str, Any] | None,
    doc_id: str,
) -> dict[tuple[str, str], dict[str, Any]]:
    """确定性兜底：同段落共现 + 端点类型唯一匹配时补边（LLM 返回空也不丢关系）。"""
    pairs: dict[tuple[str, str], dict[str, Any]] = {}
    for paragraph in _paragraphs(text):
        probe = paragraph.lower()
        present = [item for item in located if item["probe"] in probe]
        if len(present) < 2:
            continue
        for left in range(len(present)):
            for right in range(left + 1, len(present)):
                source, target = present[left], present[right]
                choice = _unambiguous_relation_choice(schema, source["type"], target["type"])
                if choice is None:
                    continue
                relation_type, swapped = choice
                if swapped:
                    source, target = target, source
                record = _pair(
                    source,
                    target,
                    relation_type=relation_type,
                    doc_id=doc_id,
                    snippet=paragraph,
                    method="schema_paragraph",
                    weak=True,
                )
                record["confidence"] = round(
                    float(record["confidence"]) * _WEAK_CONFIDENCE_FACTOR, 4
                )
                _merge(pairs, record, "schema_paragraph")
    return pairs


def _located_entities(
    text: str, entities: list[dict[str, Any]], graph_id_value: str
) -> list[dict[str, Any]]:
    """可选定位实体（实体名在原文出现）+ 稳定 ID，按实体 ID 去重（保持入参顺序）。"""
    haystack = (text or "").lower()
    located: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in entities or []:
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        # 定位探针：规范名优先，其次别名（人工改名后原名进 aliases——不这样会让改名
        # 后的实体在原文里「找不到」，丢掉它参与的全部关系）。
        probe = next(
            (
                str(candidate).lower()
                for candidate in (name, *(item.get("aliases") or []))
                if str(candidate).strip() and str(candidate).lower() in haystack
            ),
            "",
        )
        if not probe:
            continue
        key = str(item.get("entityId") or "").strip() or entity_id(
            graph_id_value, str(item.get("type") or "concept"), normalize_name(name)
        )
        if key in seen:
            continue
        seen.add(key)
        located.append(
            {
                "id": key,
                "name": name,
                "type": str(item.get("type") or "concept"),
                "aliases": [
                    str(alias).strip()
                    for alias in item.get("aliases") or []
                    if str(alias).strip()
                ],
                "confidence": _confidence(item),
                "probe": probe,
            }
        )
    return located


def _pair(
    source: dict[str, Any],
    target: dict[str, Any],
    *,
    relation_type: str,
    doc_id: str,
    snippet: str,
    method: str,
    weak: bool | None = None,
    predicate: str = "",
) -> dict[str, Any]:
    """已决策关系记录（`RelationRecord.from_dict` 可直接解析；relationId 由稳定键派生）。"""
    properties: dict[str, Any] = {"cooccurrence": 1, "methods": [method]}
    if weak is not None:
        properties["weak"] = bool(weak)
    if predicate:
        properties["predicate"] = predicate
    return {
        "type": relation_type,
        "sourceEntityId": source["id"],
        "targetEntityId": target["id"],
        "docId": doc_id,
        "confidence": round(min(source["confidence"], target["confidence"]), 4),
        "properties": properties,
        "evidence": [{"docId": doc_id, "snippet": (snippet or "")[:_SNIPPET_LIMIT]}],
    }


def _merge(pairs: dict[tuple[str, str], dict[str, Any]], record: dict[str, Any], method: str) -> None:
    """按无序对合并：同一对只保留一条边，置信度取大、共现次数累加、方法并入。"""
    key = tuple(sorted((record["sourceEntityId"], record["targetEntityId"])))
    current = pairs.get(key)
    if current is None:
        pairs[key] = record
        return
    if method == "llm_schema":
        # LLM 按 relationTypes 判定的语义类型优先于共现兜底；端点方向也随语义关系走。
        current["type"] = record["type"]
        current["sourceEntityId"] = record["sourceEntityId"]
        current["targetEntityId"] = record["targetEntityId"]
        current["evidence"] = record["evidence"]
        for key in ("weak", "predicate"):
            if key in record["properties"]:
                current["properties"][key] = record["properties"][key]
    current["confidence"] = round(max(float(current["confidence"]), float(record["confidence"])), 4)
    current["properties"]["cooccurrence"] += int(record["properties"]["cooccurrence"])
    if method not in current["properties"]["methods"]:
        current["properties"]["methods"].append(method)


def _relation_prompt(
    text: str, located: list[dict[str, Any]], schema: dict[str, Any] | None
) -> str:
    """构造关系抽取提示词；声明了 relationTypes 时严格约束，否则开放谓词。"""
    relation_types: list[dict[str, Any]] = []
    for spec in _declared_relation_specs(schema):
        sources, targets = _relation_endpoints(spec)
        relation_types.append(
            {
                "type": str(spec.get("type") or "").strip(),
                "name": str(spec.get("name") or spec.get("type") or "").strip(),
                "description": str(spec.get("description") or "").strip()[:300],
                "sourceTypes": sorted(sources),
                "targetTypes": sorted(targets),
            }
        )
    payload = {
        "graphSchema": {"relationTypes": relation_types},
        "entities": [{"name": item["name"], "type": item["type"]} for item in located],
        "text": text,
    }
    if not relation_types:
        payload["openSchema"] = True
        return (
            "You are an open-schema relation extractor for a knowledge graph.\n"
            "Use only the supplied entities and document text. Return only relations explicitly supported "
            "by the text.\n"
            "Rules:\n"
            "1. `source` and `target` MUST exactly equal names from the supplied entities.\n"
            "2. Infer a short, explicit predicate from the text and put it in both `type` and `predicate`; "
            "do not use generic `related_to` when the text states a concrete relation.\n"
            "3. `evidence` MUST be copied verbatim from the text and contain both endpoint names.\n"
            "4. Omit any relation that is only implied, crosses sentences, or lacks textual evidence.\n"
            "5. Return JSON only, with no prose or markdown: "
            '{"relations":[{"source":"...","target":"...","type":"...","predicate":"...",'
            '"evidence":"...","confidence":0.0}]}\n'
            "INPUT JSON:\n"
            + json.dumps(payload, ensure_ascii=False)
        )
    return (
        "You are an ontology-guided relation extractor for a knowledge graph.\n"
        "Use only the supplied entities and graphSchema.relationTypes. Return only relations that are "
        "explicitly supported by the text.\n"
        "Rules:\n"
        "1. `source` and `target` MUST exactly equal names from the supplied entities.\n"
        "2. `type` MUST exactly equal one graphSchema.relationTypes[].type.\n"
        "3. The direction MUST satisfy that relation type's sourceTypes/targetTypes; swap source and "
        "target when the text expresses the reverse direction.\n"
        "4. Omit any relation whose endpoint types are not allowed or whose evidence is not in the text.\n"
        "5. Return JSON only, with no prose or markdown: "
        '{"relations":[{"source":"...","target":"...","type":"...","confidence":0.0}]}\n'
        "INPUT JSON:\n"
        + json.dumps(payload, ensure_ascii=False)
    )


def _parse_relations_response(response: str) -> list[dict[str, Any]] | None:
    """解析模型关系 JSON；支持纯 JSON、代码围栏与前后少量夹带文本。"""
    raw = str(response or "").strip()
    if not raw:
        return None
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
    candidates = [raw]
    first_object, last_object = raw.find("{"), raw.rfind("}")
    if first_object >= 0 and last_object > first_object:
        candidates.append(raw[first_object : last_object + 1])
    for candidate in candidates:
        try:
            payload = json.loads(candidate)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        items = payload.get("relations")
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]
    return None


def _strict_relation_choice(
    schema: dict[str, Any] | None,
    source_type: str,
    target_type: str,
    preferred: str,
) -> tuple[str, bool] | None:
    """LLM 结果按声明类型严格校验；类型或端点不匹配时丢弃，不降级成别的类型。"""
    specs = _declared_relation_specs(schema)
    if not specs:
        return (preferred or DEFAULT_RELATION_TYPE, False)
    spec = next((item for item in specs if str(item.get("type") or "").strip() == preferred), None)
    if spec is not None:
        if _endpoints_match(spec, source_type, target_type):
            return preferred, False
        if _endpoints_match(spec, target_type, source_type):
            return preferred, True
        return None
    for item in specs:
        if _endpoints_match(item, source_type, target_type):
            return str(item["type"]).strip(), False
    for item in specs:
        if _endpoints_match(item, target_type, source_type):
            return str(item["type"]).strip(), True
    return None


def _evidence_snippet(
    text: str,
    source: str,
    target: str,
    source_aliases: list[str] | None = None,
    target_aliases: list[str] | None = None,
) -> str:
    source_keys = {value.casefold() for value in (source, *(source_aliases or [])) if value}
    target_keys = {value.casefold() for value in (target, *(target_aliases or [])) if value}
    for sentence in _sentences(text):
        lowered = sentence.lower()
        if any(key in lowered for key in source_keys | target_keys):
            return sentence
    return text


def _llm_pairs(
    text: str,
    located: list[dict[str, Any]],
    *,
    schema: dict[str, Any] | None,
    doc_id: str,
    model_id: str = "",
    provider: str = "",
    api_key: str = "",
) -> dict[tuple[str, str], dict[str, Any]]:
    """调用 LLM 抽取语义关系；严格 schema 约束类型，开放 schema 采用原文谓词。"""
    prov = str(provider or os.environ.get("GRAPH_ENGINE_LLM_PROVIDER", "") or "").strip()
    if not prov or len(located) < 2:
        return {}
    model = str(model_id or os.environ.get("GRAPH_ENGINE_LLM_MODEL", "") or "").strip() or None
    key = str(api_key or os.environ.get("GRAPH_ENGINE_LLM_API_KEY", "") or "").strip() or None
    try:
        from .llm import _extractor

        extraction = _extractor(provider=prov, model=model, api_key=key)
    except Exception as exc:  # noqa: BLE001 - 增强失败不阻断建图
        logger.warning("LLM 关系抽取初始化失败：%s", exc)
        return {}
    if extraction.provider is None or not getattr(extraction.provider, "is_available", lambda: False)():
        return {}
    try:
        response = extraction.provider.generate(
            _relation_prompt(text, located, schema), temperature=0
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM 关系抽取失败，回落规则结果：%s", exc)
        return {}
    parsed = _parse_relations_response(response)
    if parsed is None:
        logger.warning("LLM 关系返回不是可解析 JSON，回落规则结果")
        return {}

    by_name = {normalize_name(item["name"]): item for item in located}
    for item in located:
        for alias in item.get("aliases") or []:
            by_name.setdefault(normalize_name(alias), item)
    open_schema = not _declared_relation_specs(schema)
    pairs: dict[tuple[str, str], dict[str, Any]] = {}
    for item in parsed:
        source = by_name.get(normalize_name(str(item.get("source") or "")))
        target = by_name.get(normalize_name(str(item.get("target") or "")))
        relation_type = str(item.get("type") or item.get("predicate") or "").strip()
        if source is None or target is None or source["id"] == target["id"] or not relation_type:
            continue
        if open_schema:
            evidence = _open_relation_evidence(
                item,
                text,
                [source["name"], *(source.get("aliases") or [])],
                [target["name"], *(target.get("aliases") or [])],
            )
            if not evidence:
                continue
            record = _pair(
                source,
                target,
                relation_type=relation_type,
                doc_id=doc_id,
                snippet=evidence,
                method="llm_schema",
                weak=False,
                predicate=str(item.get("predicate") or relation_type).strip(),
            )
            record["confidence"] = round(
                min(float(record["confidence"]), _confidence(item)) * _LLM_EVIDENCE_FACTOR,
                4,
            )
            _merge(pairs, record, "llm_schema")
            continue
        choice = _strict_relation_choice(schema, source["type"], target["type"], relation_type)
        if choice is None:
            continue
        resolved_type, swapped = choice
        if swapped:
            source, target = target, source
        record = _pair(
            source,
            target,
            relation_type=resolved_type,
            doc_id=doc_id,
            snippet=_evidence_snippet(
                text,
                source["name"],
                target["name"],
                source.get("aliases") or [],
                target.get("aliases") or [],
            ),
            method="llm_schema",
            weak=False,
        )
        record["confidence"] = round(
            min(float(record["confidence"]), _confidence(item)), 4
        )
        _merge(pairs, record, "llm_schema")
    return pairs


def _rule_pairs(
    text: str,
    located: list[dict[str, Any]],
    *,
    schema: dict[str, Any] | None,
    doc_id: str,
    type_resolver: Callable[[dict[str, Any], dict[str, Any]], str] | None = None,
) -> dict[tuple[str, str], dict[str, Any]]:
    """规则共现：同句内两两成对（句内不见面即不产关系，避免「跨句远距离共现」噪声）。"""
    pairs: dict[tuple[str, str], dict[str, Any]] = {}
    for sentence in _sentences(text):
        probe = sentence.lower()
        present: list[tuple[int, dict[str, Any]]] = []
        for item in located:
            index = probe.find(item["probe"])
            if index >= 0:
                present.append((index, item))
        if len(present) < 2:
            continue
        present.sort(key=lambda pair: (pair[0], pair[1]["id"]))
        for left in range(len(present)):
            for right in range(left + 1, len(present)):
                source, target = present[left][1], present[right][1]
                preferred = type_resolver(source, target) if type_resolver is not None else ""
                choice = _relation_for_pair(schema, source["type"], target["type"], preferred)
                if choice is None:
                    continue
                relation_type, swapped = choice
                if swapped:
                    source, target = target, source
                record = _pair(
                    source,
                    target,
                    relation_type=relation_type,
                    doc_id=doc_id,
                    snippet=sentence,
                    method="rule_cooccurrence",
                    weak=True,
                )
                record["confidence"] = round(
                    float(record["confidence"]) * _WEAK_CONFIDENCE_FACTOR, 4
                )
                _merge(pairs, record, "rule_cooccurrence")
    return pairs


def _relation_extractor(method: str = _SEMANTICA_METHOD) -> Any | None:
    """惰性构造 semantica `RelationExtractor`（守卫式；不可用返回 None）。"""
    try:
        from semantica.semantic_extract.relation_extractor import RelationExtractor

        return RelationExtractor(method=method)
    except Exception as exc:  # noqa: BLE001 - 依赖缺失/构造失败一律降级
        logger.warning("semantica RelationExtractor 不可用：%s", exc)
        return None


def _to_spans(text: str, located: list[dict[str, Any]]) -> list[Any]:
    """已定位实体 → semantica span Entity（semantica 关系抽取需要字符区间）。"""
    from semantica.semantic_extract.ner_extractor import Entity

    haystack = text.lower()
    spans: list[Any] = []
    for item in located:
        start = haystack.find(item["probe"])
        if start < 0:
            continue
        spans.append(
            Entity(
                text=item["name"],
                label=item["type"],
                start_char=start,
                end_char=start + len(item["probe"]),
                confidence=item["confidence"],
                metadata={},
            )
        )
    return spans


def _semantica_pairs(
    text: str,
    located: list[dict[str, Any]],
    *,
    schema: dict[str, Any] | None,
    doc_id: str,
) -> dict[tuple[str, str], dict[str, Any]]:
    """semantica 共现抽取（可选增强）：只保留两端都在本引擎实体集内的候选。"""
    extractor = _relation_extractor()
    if extractor is None:
        return {}
    spans = _to_spans(text, located)
    if len(spans) < 2:
        return {}
    relations = extractor.extract_relations(text, spans)
    if not isinstance(relations, list):
        return {}

    by_probe = {item["probe"]: item for item in located}
    declared = {str(item.get("type") or "").strip() for item in _declared_relation_specs(schema)}
    pairs: dict[tuple[str, str], dict[str, Any]] = {}
    for relation in relations:
        subject = getattr(relation, "subject", None)
        object_ = getattr(relation, "object", None)
        source = by_probe.get(str(getattr(subject, "text", "") or "").strip().lower())
        target = by_probe.get(str(getattr(object_, "text", "") or "").strip().lower())
        if source is None or target is None or source["id"] == target["id"]:
            continue
        predicate = str(getattr(relation, "predicate", "") or "").strip()
        choice = _relation_for_pair(
            schema,
            source["type"],
            target["type"],
            predicate if predicate in declared else "",
        )
        if choice is None:
            continue
        relation_type, swapped = choice
        if swapped:
            source, target = target, source
        record = _pair(
            source,
            target,
            relation_type=relation_type,
            doc_id=doc_id,
            snippet=str(getattr(relation, "context", "") or "") or text,
            method="semantica_cooccurrence",
            weak=True,
        )
        confidence = getattr(relation, "confidence", None)
        if isinstance(confidence, (int, float)):
            record["confidence"] = round(min(float(confidence), float(record["confidence"])), 4)
        record["confidence"] = round(
            float(record["confidence"]) * _WEAK_CONFIDENCE_FACTOR, 4
        )
        _merge(pairs, record, "semantica_cooccurrence")
    return pairs


def extract_text_relations(
    text: str,
    entities: list[dict[str, Any]],
    *,
    schema: dict[str, Any] | None = None,
    graph_id_value: str = "",
    doc_id: str = "",
    llm: bool = False,
    model_id: str = "",
    provider: str = "",
    api_key: str = "",
    type_resolver: Callable[[dict[str, Any], dict[str, Any]], str] | None = None,
) -> list[dict[str, Any]]:
    """文本 + 候选实体 → 已决策关系列表（规则共现为主，``llm`` 开启时叠加语义增强）。

    ``type_resolver`` 为人工修正沉淀的关系类型解析器（P4，``ExtractionConstraints``
    提供）；缺省 None 时按 schema 推导的单一类型落边，行为与既有口径一致。

    ``llm=True`` 时先按 ``graphSchema.relationTypes`` 抽语义关系；未声明关系类型时
    开放抽取原文谓词，但要求证据同时回指两端。随后叠加 semantica 共现弱边；
    任何增强失败都只降级，不影响规则结果。
    """
    body = text or ""
    located = _located_entities(body, entities, graph_id_value)
    if len(located) < 2:
        return []

    pairs = _rule_pairs(
        body, located, schema=schema, doc_id=doc_id, type_resolver=type_resolver
    )
    if llm:
        try:
            for record in _llm_pairs(
                body,
                located,
                schema=schema,
                doc_id=doc_id,
                model_id=model_id,
                provider=provider,
                api_key=api_key,
            ).values():
                _merge(pairs, record, "llm_schema")
        except Exception as exc:  # noqa: BLE001 - 增强失败回落规则结果，不阻断建图
            logger.warning("LLM 关系增强失败，回落规则结果：%s", exc)
        try:
            for record in _semantica_pairs(
                body, located, schema=schema, doc_id=doc_id
            ).values():
                _merge(pairs, record, "semantica_cooccurrence")
        except Exception as exc:  # noqa: BLE001 - 增强失败回落规则结果，不阻断建图
            logger.warning("semantica 关系增强失败，回落规则结果：%s", exc)
        try:
            for record in _schema_paragraph_pairs(
                body, located, schema=schema, doc_id=doc_id
            ).values():
                _merge(pairs, record, "schema_paragraph")
        except Exception as exc:  # noqa: BLE001
            logger.warning("schema 段落关系兜底失败：%s", exc)

    for record in pairs.values():
        record["properties"]["methods"] = sorted(set(record["properties"]["methods"]))
    return list(pairs.values())
