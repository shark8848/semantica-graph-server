"""Celery 协议面：异步任务（build / merge / deprecate / export）。

任务与 HTTP async 模式共用 application 层；连接形态（单机 / 副本 / 哨兵）由
GRAPH_ENGINE_CELERY_* 环境变量经 ikc_sdk.celery 解析，默认 redis://localhost:6379/0。
celery_enabled（GRAPH_ENGINE_CELERY_ENABLED）
为 False 时只登记 pending job、不投递，也绝不触碰 broker。
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from ikc_sdk.celery import CeleryFactory
from ikc_sdk.core.models.graph_task import validate_graph_task_payload
from ikc_sdk.core.queues import (
    GRAPH_ENGINE_TASK_BY_OP,
    TASK_GRAPH_ENGINE_BUILD,
    TASK_GRAPH_ENGINE_DEPRECATE_DOC,
    TASK_GRAPH_ENGINE_EXPORT,
    TASK_GRAPH_ENGINE_MERGE,
    TASK_GRAPH_ENGINE_ONTOLOGY_CANDIDATES,
    TASK_GRAPH_ENGINE_ONTOLOGY_VALIDATE_GRAPH,
)

from ..config import Settings
from ..runtime import get_service

# 模块级快照：仅用于 import 时固定 worker 的 broker/backend；
# 投递开关 dispatch_job 每次调用重新读取 Settings，以便运行时按环境变量判断。
_settings = Settings()

logger = logging.getLogger(__name__)

# 单机 / 副本形态以 Settings 派生 URL 为准（工厂的入参口径）；哨兵形态由
# GRAPH_ENGINE_CELERY_SENTINEL_* 生成，入参与 GRAPH_ENGINE_CELERY_BROKER* 都不参与。
celery_app = CeleryFactory.create(
    "graph_engine",
    prefix="GRAPH_ENGINE_CELERY",
    broker_url=_settings.celery_broker,
    result_backend=_settings.celery_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_track_started=True,
    timezone="UTC",
    enable_utc=True,
    task_default_queue=_settings.celery_queue,
)


def _run_job(job_id: str, run: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """执行任务体并把**终态**回写引擎 job 表（HTTP async / G-07 轮询据此判定）。

    异常必须落 `failed` + `error`：引擎只在成功时回写 job 的话，任务抛异常（如目标图谱不存在）
    会让作业永远停在 `pending`，调用方只能靠轮询超时猜失败。异常照旧向上抛，Celery 保持
    标准的 FAILURE 语义。
    """
    try:
        result = run()
    except Exception as exc:
        if job_id:
            get_service().store.update_job(job_id, status="failed", error=str(exc))
        raise
    if job_id:
        get_service().store.update_job(job_id, status="success", result=result)
    return result


@celery_app.task(name=TASK_GRAPH_ENGINE_BUILD)
def build_task(
    graph_id: str,
    entities: list[dict[str, Any]] | None = None,
    relations: list[dict[str, Any]] | None = None,
    text: str = "",
    doc_id: str = "",
    title: str = "",
    llm: bool = False,
    job_id: str = "",
    constraints: dict[str, Any] | None = None,
    schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """建图任务：--text 走规则抽取（可开 LLM 增强）；否则走显式记录。

    ``constraints``（P4）为随作业载荷下发的抽取约束画像（人工修正沉淀），worker 侧
    与按图沉淀画像合并后生效。

    ``schema`` 为随作业载荷下发的 graphSchema（core 的**当前权威**值）：抽取按它给实体分类，
    缺省回落图谱创建时的快照。
    """
    svc = get_service()
    if text:
        return _run_job(
            job_id,
            lambda: svc.build_from_text(
                graph_id, text=text, doc_id=doc_id, title=title, llm=llm,
                constraints=constraints, schema=schema,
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


@celery_app.task(name=TASK_GRAPH_ENGINE_MERGE)
def merge_task(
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


@celery_app.task(name=TASK_GRAPH_ENGINE_DEPRECATE_DOC)
def deprecate_doc_task(graph_id: str, doc_id: str, job_id: str = "") -> dict[str, Any]:
    """按 docId 增量废弃任务。"""
    svc = get_service()
    return _run_job(job_id, lambda: svc.deprecate_doc(graph_id, doc_id=doc_id))


@celery_app.task(name=TASK_GRAPH_ENGINE_EXPORT)
def export_task(graph_id: str, format: str = "jsonl", job_id: str = "") -> dict[str, Any]:
    """导出任务。"""
    svc = get_service()
    return _run_job(job_id, lambda: svc.export(graph_id, format=format))


@celery_app.task(name=TASK_GRAPH_ENGINE_ONTOLOGY_CANDIDATES)
def ontology_candidates_task(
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


@celery_app.task(name=TASK_GRAPH_ENGINE_ONTOLOGY_VALIDATE_GRAPH)
def ontology_validate_graph_task(
    graph_id: str,
    payload: dict[str, Any] | None = None,
    max_issues: int = 200,
    job_id: str = "",
) -> dict[str, Any]:
    """O-22 实例级一致性体检异步作业。"""
    svc = get_service()
    return _run_job(
        job_id,
        lambda: svc.validate_graph_ontology(graph_id, payload=payload or {}, max_issues=max_issues),
    )


def _flag(value: Any) -> bool:
    """宽松布尔解析（payload 可能是 JSON bool 或字符串）。"""
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "yes")


def dispatch_job(
    job_id: str,
    graph_id: str,
    task: str,
    payload: dict[str, Any] | None = None,
) -> bool:
    """把已登记 job 投递到 Celery broker；成功返回 True，否则返回 False。

    task 映射：build/build_text → build_task（text 建图时把 text/title/llm 传入
    build_task 参数）；merge → merge_task；
    deprecate_doc → deprecate_doc_task；export → export_task。
    未启用 celery_enabled 或 task 未知时返回 False（仅告警，不抛异常），
    且未启用时绝不连接 broker（本地无 Redis 也不报错/挂起）。
    """
    payload = dict(payload or {})
    task_name = GRAPH_ENGINE_TASK_BY_OP.get(task)
    if task_name is None:
        logger.warning("未知 Celery job task：%s（job_id=%s），跳过投递", task, job_id)
        return False
    if task in ("build", "build_text"):
        if task == "build_text":
            task_kwargs = {
                "text": str(payload.get("text") or ""),
                "doc_id": str(payload.get("docId") or ""),
                "title": str(payload.get("title") or ""),
                "llm": _flag(payload.get("llm")),
                "constraints": payload.get("constraints") or None,
                "schema": payload.get("graphSchema") or None,
            }
        else:
            task_kwargs = {
                "entities": payload.get("entities") or [],
                "relations": payload.get("relations") or [],
                "doc_id": str(payload.get("docId") or ""),
                "constraints": payload.get("constraints") or None,
            }
    elif task == "merge":
        task_kwargs = {
            "entities": payload.get("entities") or [],
            "relations": payload.get("relations") or [],
            "doc_id": str(payload.get("docId") or ""),
        }
    elif task == "deprecate_doc":
        task_kwargs = {"doc_id": str(payload.get("docId") or "")}
    elif task == "export":
        task_kwargs = {"format": str(payload.get("format") or "jsonl")}
    elif task == "ontology_candidates":
        task_kwargs = {
            "ontology_id": str(payload.get("ontologyId") or ""),
            "max_classes": int(payload.get("maxClasses") or 40),
        }
    elif task == "ontology_validate_graph":
        task_kwargs = {
            "payload": payload,
            "max_issues": int(payload.get("maxIssues") or 200),
        }
    settings = Settings()
    if not settings.celery_enabled:
        return False
    try:
        task_payload = validate_graph_task_payload(
            task, {"graph_id": graph_id, **task_kwargs, "job_id": job_id}
        )
    except ValueError as exc:
        logger.warning("Celery job 载荷非法：%s（job_id=%s）：%s", task, job_id, exc)
        return False
    celery_app.tasks[task_name].apply_async(
        kwargs=task_payload.to_kwargs(),
        queue=settings.celery_queue,
    )
    return True


def worker_main(argv: list[str] | None = None) -> None:
    """启动 worker（供 `graph-engine serve worker` 调用）。"""
    from ..logging_setup import configure_logging

    configure_logging(level=_settings.log_level, log_center=_settings.log_center)
    celery_app.worker_main(argv or ["worker", "-l", "info"])


# prefork 子进程丢失 handler 投递线程：注册 worker_process_init 重建钩子（幂等，失败不阻断）
from ..logging_setup import attach_celery_fork_hook  # noqa: E402

attach_celery_fork_hook(celery_app)
