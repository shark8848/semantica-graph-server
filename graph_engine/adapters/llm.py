"""LLM 建图增强适配层：按 graphSchema 从正文抽取带类型的实体。

semantica 0.6.5 的 ``LLMExtraction._parse_entity_response`` 只回填 metadata，
不会采用模型返回的类型；因此本适配层直接调用其 provider，解析模型返回的 JSON。

本模块守卫式依赖：provider 未配置、semantica 不可导入、provider 初始化失败或
无凭据时一律**确定降级**（返回原候选 + meta 说明），不抛错。
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Sequence
from typing import Any

from ..domain.ids import normalize_name
from ..logging_setup import trace_id_var

logger = logging.getLogger("graph_engine.llm")

#: 进程内可用性缓存：semantica semantic_extract 是否可导入
_llm_modules_available: bool | None = None


def llm_modules_available() -> bool:
    """semantica LLM 抽取模块是否可导入（守卫式，仅探测一次）。"""
    global _llm_modules_available
    if _llm_modules_available is not None:
        return _llm_modules_available
    try:
        import semantica.semantic_extract  # noqa: F401

        _llm_modules_available = True
    except Exception as exc:
        logger.warning("semantica semantic_extract 不可用：%s", exc)
        _llm_modules_available = False
    return _llm_modules_available


def _env_bool(key: str, default: bool = False) -> bool:
    return os.environ.get(key, "").strip().lower() in ("1", "true", "yes") if os.environ.get(key) else default


_LINEAGE_HEADERS = ("X-IKC-Parent-Task-Id", "X-IKC-Root-Task-Id", "X-Request-Id")


def _task_lineage_headers() -> dict[str, str]:
    """当前 Celery 任务 → AIGW 可识别的父子任务头；无任务上下文时返回空。"""
    try:
        from celery import current_app

        request = getattr(current_app.current_task, "request", None)
    except Exception:  # pragma: no cover - Celery 未安装/上下文实现差异
        return {}
    if request is None:
        return {}
    parent_id = str(getattr(request, "id", "") or "").strip()
    root_id = str(getattr(request, "root_id", "") or parent_id).strip()
    headers: dict[str, str] = {}
    if parent_id:
        headers["X-IKC-Parent-Task-Id"] = parent_id
    if root_id:
        headers["X-IKC-Root-Task-Id"] = root_id
    trace_id = trace_id_var.get()
    if trace_id:
        headers["X-Request-Id"] = trace_id
    return headers


def _extractor(*, provider: str, model: str | None, api_key: str | None) -> Any:
    """构造 semantica ``LLMExtraction``，仅复用其 provider 初始化能力。"""
    from semantica.semantic_extract import LLMExtraction

    extraction = LLMExtraction(provider=provider, model=model, api_key=api_key)
    client = getattr(getattr(extraction, "provider", None), "client", None)
    if client is not None and hasattr(client, "with_options"):
        # semantica 会池化 provider；显式替换整组链路头，避免上一任务的父子 ID 残留到下一个任务。
        inherited = dict(getattr(client, "_custom_headers", {}) or {})
        for name in _LINEAGE_HEADERS:
            inherited.pop(name, None)
        inherited.update(_task_lineage_headers())
        extraction.provider.client = client.with_options(set_default_headers=inherited)
    return extraction


def _entity_type_specs(
    schema: dict[str, Any] | None, allowed_types: Sequence[str] = ()
) -> list[dict[str, Any]]:
    """graphSchema 实体类型 → 精简提示词/匹配规格。"""
    specs: list[dict[str, Any]] = []
    for item in (schema or {}).get("entityTypes") or []:
        if not isinstance(item, dict):
            continue
        type_name = str(item.get("type") or "").strip()
        if not type_name:
            continue
        properties = [
            str(prop.get("name") or "").strip()
            for prop in (item.get("properties") or [])
            if isinstance(prop, dict) and str(prop.get("name") or "").strip()
        ]
        specs.append(
            {
                "type": type_name,
                "name": str(item.get("name") or type_name).strip(),
                "description": str(item.get("description") or "").strip()[:400],
                "properties": properties[:30],
                "aliases": [str(x).strip() for x in (item.get("aliases") or []) if str(x).strip()],
            }
        )
    if specs:
        return specs
    return [
        {
            "type": str(item).strip(),
            "name": str(item).strip(),
            "description": "",
            "properties": [],
            "aliases": [],
        }
        for item in allowed_types
        if str(item).strip()
    ]


def _type_keys(spec: dict[str, Any]) -> set[str]:
    keys = {normalize_name(spec.get("type")), normalize_name(spec.get("name"))}
    keys.update(normalize_name(item) for item in spec.get("aliases") or [])
    return {item for item in keys if item}


def initial_entity_type(name: str, schema: dict[str, Any] | None) -> str:
    """无 LLM 时的保守分类：单类型直接采用；多类型只在名称精确命中时采用。"""
    if _is_structural_name(name):
        return ""
    specs = _entity_type_specs(schema)
    if not specs:
        return "concept"
    if len(specs) == 1:
        return specs[0]["type"]
    key = normalize_name(name)
    matches = [spec["type"] for spec in specs if key and key in _type_keys(spec)]
    return matches[0] if len(matches) == 1 else ""


def _entity_prompt(
    text: str,
    candidates: list[dict[str, Any]],
    specs: list[dict[str, Any]],
    *,
    open_schema: bool = False,
) -> str:
    """构造可回证的实体抽取提示词；文本/结构均以 JSON 数据段注入。"""
    schema_payload = {
        "entityTypes": [
            {
                "type": spec["type"],
                "description": spec["description"],
                "properties": spec["properties"],
            }
            for spec in specs
        ]
    }
    payload = {
        "graphSchema": schema_payload,
        "text": text,
        "candidateTerms": [str(item.get("name") or "") for item in candidates if item.get("name")],
    }
    if open_schema:
        payload["openSchema"] = True
        return (
            "You are an open-schema entity extractor for a knowledge graph.\n"
            "Use the document text. Extract concrete entities explicitly supported by the text and infer a "
            "short, specific type for each entity.\n"
            "Rules:\n"
            "1. `type` MUST be a short noun phrase grounded in the text; use `concept` only when no better "
            "type is clear.\n"
            "2. Every entity MUST include `evidence` copied verbatim from the text, and that evidence MUST "
            "contain the entity name.\n"
            "3. Exclude document headings, chapter/article numbers, table headers, units, sentence fragments, "
            "and generic structural labels.\n"
            "4. Candidate terms are hints only; omit non-instances and extract additional concrete entities "
            "named in the text.\n"
            "5. Return JSON only, with no prose or markdown: "
            '{"entities":[{"name":"...","type":"...","aliases":["..."],'
            '"evidence":"...","confidence":0.0}]}\n'
            "INPUT JSON:\n"
            + json.dumps(payload, ensure_ascii=False)
        )
    return (
        "You are an ontology-guided entity extractor for a knowledge graph.\n"
        "Use the supplied graphSchema and document text. Extract only concrete entities that are "
        "explicitly supported by the text and belong to one declared entity type.\n"
        "Rules:\n"
        "1. `type` MUST exactly equal one graphSchema.entityTypes[].type.\n"
        "2. Exclude document headings, chapter/article numbers, table headers, units, sentence fragments, "
        "and generic structural labels such as 'document number' or 'policy level'.\n"
        "3. Use type descriptions and properties to disambiguate; do not guess a type just because a "
        "substring appears in the text.\n"
        "4. Candidate terms are hints only; omit any candidate that is not a real instance. You may also "
        "extract additional concrete entities named in the text.\n"
        "5. Return JSON only, with no prose or markdown: "
        '{"entities":[{"name":"...","type":"...","confidence":0.0}]}\n'
        "INPUT JSON:\n"
        + json.dumps(payload, ensure_ascii=False)
    )


_JSON_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_STRUCTURAL_NAME = re.compile(
    r"^(?:第[0-9一二三四五六七八九十百千]+[章节条款篇部]|[0-9]+(?:\.[0-9]+)+[\s、.．])"
)
_STRUCTURAL_LABELS = {
    "文档编号", "文件编号", "政策层级", "上位依据", "下游文档", "目录", "前言",
    "总则", "说明", "附件", "附录", "编号", "序号", "单位", "备注",
}


def _is_structural_name(name: str) -> bool:
    text = str(name or "").strip()
    return text in _STRUCTURAL_LABELS or bool(_STRUCTURAL_NAME.match(text))


def _span_key(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _evidence_snippets(entity: dict[str, Any]) -> list[str]:
    raw = entity.get("evidence")
    if isinstance(raw, str):
        return [raw] if raw.strip() else []
    if not isinstance(raw, list):
        return []
    snippets: list[str] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            snippets.append(item)
        elif isinstance(item, dict):
            snippet = str(item.get("snippet") or item.get("quote") or item.get("text") or "").strip()
            if snippet:
                snippets.append(snippet)
    return snippets


def _textual_entity_evidence(
    entity: dict[str, Any], text: str, name: str, aliases: list[str]
) -> str:
    """开放 schema 的实体证据：片段必须在原文中，且包含实体名或别名。"""
    text_key = _span_key(text)
    name_keys = {_span_key(name), *(_span_key(alias) for alias in aliases)}
    name_keys.discard("")
    for snippet in _evidence_snippets(entity):
        snippet_key = _span_key(snippet)
        if snippet_key and snippet_key in text_key and any(key in snippet_key for key in name_keys):
            return snippet.strip()
    return ""


def _parse_entities_response(response: str) -> list[dict[str, Any]] | None:
    """解析模型 JSON；支持纯 JSON、代码围栏与前后夹带少量文本。失败返回 None。"""
    raw = str(response or "").strip()
    if not raw:
        return None
    raw = _JSON_FENCE.sub("", raw).strip()
    candidates = [raw]
    first_object, last_object = raw.find("{"), raw.rfind("}")
    if first_object >= 0 and last_object > first_object:
        candidates.append(raw[first_object : last_object + 1])
    first_array, last_array = raw.find("["), raw.rfind("]")
    if first_array >= 0 and last_array > first_array:
        candidates.append(raw[first_array : last_array + 1])
    for candidate in candidates:
        try:
            payload = json.loads(candidate)
        except (TypeError, ValueError):
            continue
        items = payload.get("entities") if isinstance(payload, dict) else payload
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]
    return None


def _confidence(item: dict[str, Any], default: float = 1.0) -> float:
    try:
        value = float(item.get("confidence"))
    except (TypeError, ValueError):
        return default
    return round(min(max(value, 0.0), 1.0), 4)


def enhance_text_entities(
    text: str,
    candidates: list[dict[str, Any]],
    *,
    provider: str = "",
    model: str = "",
    api_key: str = "",
    allowed_types: Sequence[str] = (),
    schema: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """按 graphSchema 抽取实体；无声明类型时开放抽取并要求原文证据。"""
    prov = str(provider or os.environ.get("GRAPH_ENGINE_LLM_PROVIDER", "") or "").strip()
    if not prov:
        return list(candidates), {
            "enabled": False,
            "reason": "未配置 LLM provider（GRAPH_ENGINE_LLM_PROVIDER）",
        }
    if not llm_modules_available():
        return list(candidates), {"enabled": False, "reason": "semantica semantic_extract 不可用"}

    model_name = str(model or os.environ.get("GRAPH_ENGINE_LLM_MODEL", "") or "").strip() or None
    key = str(api_key or os.environ.get("GRAPH_ENGINE_LLM_API_KEY", "") or "").strip() or None

    specs = _entity_type_specs(schema, allowed_types)
    allowed = {spec["type"] for spec in specs}
    open_schema = not allowed
    located = sum(
        1
        for item in candidates
        if str(item.get("name") or "").strip()
        and str(item.get("name") or "").strip() in (text or "")
    )
    if located == 0 and not open_schema:
        return list(candidates), {
            "enabled": True,
            "provider": prov,
            "model": model_name or "",
            "reason": "候选实体均未在文本中定位到 span，跳过 LLM 增强",
            "located": 0,
        }

    try:
        extraction = _extractor(provider=prov, model=model_name, api_key=key)
    except Exception as exc:  # pragma: no cover - 双保险（LLMExtraction 内部已吞错）
        logger.warning("LLMExtraction 初始化失败：%s", exc)
        return list(candidates), {"enabled": False, "reason": f"LLMExtraction 初始化失败：{exc}"}

    if extraction.provider is None or not getattr(extraction.provider, "is_available", lambda: False)():
        return list(candidates), {
            "enabled": True,
            "provider": prov,
            "model": model_name or "",
            "reason": "provider 不可用（缺凭据/初始化失败），保持原候选",
            "located": located,
            "enhanced": 0,
        }

    prompt = _entity_prompt(str(text or ""), candidates, specs, open_schema=open_schema)
    try:
        response = extraction.provider.generate(prompt, temperature=0)
    except Exception as exc:  # noqa: BLE001 - LLM 失败不阻断建图
        logger.warning("LLM 实体抽取失败：%s", exc)
        return list(candidates), {
            "enabled": True,
            "provider": prov,
            "model": model_name or "",
            "reason": f"LLM 调用失败：{exc}",
            "located": located,
            "enhanced": 0,
        }
    parsed = _parse_entities_response(response)
    if parsed is None:
        return list(candidates), {
            "enabled": True,
            "provider": prov,
            "model": model_name or "",
            "reason": "LLM 返回不是可解析的 JSON，保持原候选",
            "located": located,
            "enhanced": 0,
        }

    by_name = {normalize_name(item.get("name")): dict(item) for item in candidates}
    default_doc_id = next((str(item.get("docId") or "") for item in candidates if item.get("docId")), "")
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    evidence_dropped = 0
    for entity in parsed:
        if entity.get("drop") is True or entity.get("keep") is False:
            continue
        name = str(entity.get("name") or entity.get("text") or "").strip()
        label = str(entity.get("type") or entity.get("label") or "").strip()
        aliases = [str(item).strip() for item in entity.get("aliases") or [] if str(item).strip()]
        name_key = normalize_name(name)
        evidence = ""
        if open_schema:
            label = label or "concept"
            evidence = _textual_entity_evidence(entity, str(text or ""), name, aliases)
            if not evidence:
                evidence_dropped += 1
                continue
        if (
            not name
            or _is_structural_name(name)
            or name not in str(text or "")
            or (not open_schema and label not in allowed)
            or name_key in seen
        ):
            continue
        base = by_name.get(name_key, {})
        doc_id = str(base.get("docId") or default_doc_id)
        merged_aliases = [str(item).strip() for item in base.get("aliases") or [] if str(item).strip()]
        for alias in aliases:
            if normalize_name(alias) != name_key and alias not in merged_aliases:
                merged_aliases.append(alias)
        merged: dict[str, Any] = {
            **base,
            "name": str(base.get("name") or name),
            "type": label,
            "docId": doc_id,
            "confidence": _confidence(entity, float(base.get("confidence") or 1.0)),
        }
        if merged_aliases:
            merged["aliases"] = merged_aliases
        if evidence:
            merged["evidence"] = [{"docId": doc_id, "snippet": evidence[:200]}]
        seen.add(name_key)
        output.append(merged)

    return output, {
        "enabled": True,
        "provider": prov,
        "model": model_name or "",
        "openSchema": open_schema,
        "located": located,
        "enhanced": len(output),
        "evidenceDropped": evidence_dropped,
        "dropped": max(0, len(candidates) - len(output)),
        "total": len(output),
    }
