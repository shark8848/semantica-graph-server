"""Pure Celery task bodies shared by the native worker and IKC registrar.

This module must not create or import a Celery app. The native worker decorates
these functions in ``graph_engine.interfaces.celery_app``; the registrar imports
them directly and registers them on its own app.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from ikc_sdk.core.models.graph_task import validate_graph_task_payload

from ..runtime import get_service


_TM_PROTOCOL_FIELDS = frozenset(
    {"taskId", "reqId", "traceId", "taskStrategy", "apiName", "category"}
)


def _run_job(job_id: str, run: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """执行任务体并把终态回写引擎 job 表。"""
    try:
        result = run()
    except Exception as exc:
        if job_id:
            get_service().store.update_job(job_id, status="failed", error=str(exc))
        raise
    if job_id:
        get_service().store.update_job(job_id, status="success", result=result)
    return result


def _as_mapping(payload: Any, kwargs: dict[str, Any]) -> dict[str, Any]:
    """接受引擎直投（kwargs）与 TM 的 ``args=(payload_json,)`` 两种调用形态。"""
    if payload is None:
        return dict(kwargs)
    value = payload
    if isinstance(value, (str, bytes, bytearray)):
        value = json.loads(value)
    if not isinstance(value, dict):
        raise ValueError("graph task payload must be a JSON object")
    body = value.get("body")
    wrapped = isinstance(body, dict)
    business = dict(body) if wrapped else dict(value)
    if wrapped:
        for key in _TM_PROTOCOL_FIELDS:
            business.pop(key, None)
    return business


def _text(data: dict[str, Any], *keys: str, default: str = "") -> str:
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return str(value)
    return default


def _validate_tm(task: str, payload: Any, data: dict[str, Any]) -> None:
    """TM 信封按共享载荷模型校验；原生 `kwargs` 由任务签名自行约束。"""
    if payload is not None:
        validate_graph_task_payload(task, data)


def _flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes")


def _build(
    graph_id: str,
    entities: list[dict[str, Any]] | None = None,
    relations: list[dict[str, Any]] | None = None,
    text: str = "",
    file_id: str = "",
    doc_id: str = "",
    title: str = "",
    llm: bool = False,
    job_id: str = "",
    constraints: dict[str, Any] | None = None,
    schema: dict[str, Any] | None = None,
    kb_id: str = "",
    model_id: str = "",
) -> dict[str, Any]:
    """建图任务：有 ``text`` / ``file_id`` 走抽取，否则按显式记录写入。"""
    svc = get_service()
    if kb_id.strip():
        svc.ensure_graph(graph_id, kb_id=kb_id, name=graph_id, schema=schema or {})
    if text or file_id:
        return _run_job(
            job_id,
            lambda: svc.build_from_text(
                graph_id,
                text=text,
                file_id=file_id,
                doc_id=doc_id,
                title=title,
                llm=llm,
                constraints=constraints,
                schema=schema,
                model_id=model_id,
            ),
        )
    return _run_job(
        job_id,
        lambda: svc.build_from_records(
            graph_id,
            entities=entities or [],
            relations=relations or [],
            doc_id=doc_id,
            constraints=constraints,
        ),
    )


def build(payload: Any = None, **kwargs: Any) -> dict[str, Any]:
    data = _as_mapping(payload, kwargs)
    _validate_tm("build", payload, data)
    return _build(
        _text(data, "graph_id", "graphId"),
        entities=data.get("entities") or [],
        relations=data.get("relations") or [],
        text=_text(data, "text"),
        file_id=_text(data, "file_id", "fileId"),
        doc_id=_text(data, "doc_id", "docId"),
        title=_text(data, "title"),
        llm=_flag(data.get("llm")),
        job_id=_text(data, "job_id", "jobId"),
        constraints=data.get("constraints") or None,
        schema=data.get("schema") or data.get("graphSchema") or None,
        kb_id=_text(data, "kb_id", "kbId"),
        model_id=_text(data, "model_id", "modelId"),
    )


def _merge(
    graph_id: str,
    entities: list[dict[str, Any]] | None = None,
    relations: list[dict[str, Any]] | None = None,
    doc_id: str = "",
    job_id: str = "",
) -> dict[str, Any]:
    """增量合并任务。"""
    svc = get_service()
    return _run_job(
        job_id,
        lambda: svc.merge_records(
            graph_id, entities=entities or [], relations=relations or [], doc_id=doc_id
        ),
    )


def merge(payload: Any = None, **kwargs: Any) -> dict[str, Any]:
    data = _as_mapping(payload, kwargs)
    _validate_tm("merge", payload, data)
    return _merge(
        _text(data, "graph_id", "graphId"),
        entities=data.get("entities") or [],
        relations=data.get("relations") or [],
        doc_id=_text(data, "doc_id", "docId"),
        job_id=_text(data, "job_id", "jobId"),
    )


def _deprecate_doc(graph_id: str, doc_id: str, job_id: str = "") -> dict[str, Any]:
    """按 docId 增量废弃任务。"""
    svc = get_service()
    return _run_job(job_id, lambda: svc.deprecate_doc(graph_id, doc_id=doc_id))


def deprecate_doc(payload: Any = None, **kwargs: Any) -> dict[str, Any]:
    data = _as_mapping(payload, kwargs)
    _validate_tm("deprecate_doc", payload, data)
    return _deprecate_doc(
        _text(data, "graph_id", "graphId"),
        _text(data, "doc_id", "docId"),
        _text(data, "job_id", "jobId"),
    )


def _export(graph_id: str, format: str = "jsonl", job_id: str = "") -> dict[str, Any]:
    """导出任务。"""
    svc = get_service()
    return _run_job(job_id, lambda: svc.export(graph_id, format=format))


def export(payload: Any = None, **kwargs: Any) -> dict[str, Any]:
    data = _as_mapping(payload, kwargs)
    _validate_tm("export", payload, data)
    return _export(
        _text(data, "graph_id", "graphId"),
        _text(data, "format", default="jsonl"),
        _text(data, "job_id", "jobId"),
    )


def _ontology_candidates(
    graph_id: str,
    ontology_id: str = "",
    max_classes: int = 40,
    job_id: str = "",
) -> dict[str, Any]:
    """O-23 候选生成为异步作业（大图生成耗时长，复用 G-07 轮询）。"""
    svc = get_service()
    return _run_job(
        job_id,
        lambda: svc.generate_ontology_candidates(
            graph_id, ontology_id=ontology_id, max_classes=max_classes
        ),
    )


def ontology_candidates(payload: Any = None, **kwargs: Any) -> dict[str, Any]:
    data = _as_mapping(payload, kwargs)
    _validate_tm("ontology_candidates", payload, data)
    return _ontology_candidates(
        _text(data, "graph_id", "graphId"),
        ontology_id=_text(data, "ontology_id", "ontologyId"),
        max_classes=int(data.get("max_classes") or data.get("maxClasses") or 40),
        job_id=_text(data, "job_id", "jobId"),
    )


def _ontology_validate_graph(
    graph_id: str,
    validation_payload: dict[str, Any] | None = None,
    max_issues: int = 200,
    job_id: str = "",
) -> dict[str, Any]:
    """O-22 实例级一致性体检异步作业。"""
    svc = get_service()
    return _run_job(
        job_id,
        lambda: svc.validate_graph_ontology(
            graph_id, payload=validation_payload or {}, max_issues=max_issues
        ),
    )


def ontology_validate_graph(payload: Any = None, **kwargs: Any) -> dict[str, Any]:
    data = _as_mapping(payload, kwargs)
    _validate_tm("ontology_validate_graph", payload, data)
    validation_payload = data.get("payload")
    return _ontology_validate_graph(
        _text(data, "graph_id", "graphId"),
        validation_payload=validation_payload if isinstance(validation_payload, dict) else None,
        max_issues=int(data.get("max_issues") or data.get("maxIssues") or 200),
        job_id=_text(data, "job_id", "jobId"),
    )
