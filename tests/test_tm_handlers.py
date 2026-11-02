"""Graph Celery handler 的 TM 信封与任务级模型兼容测试。"""

from __future__ import annotations

import inspect
import json

import pytest

from graph_engine.celery_tasks import handlers
from graph_engine.interfaces import celery_app as tasks


class _Store:
    def __init__(self) -> None:
        self.jobs: list[tuple[str, dict]] = []

    def update_job(self, job_id: str, **kwargs) -> None:
        self.jobs.append((job_id, kwargs))


class _Service:
    def __init__(self) -> None:
        self.store = _Store()
        self.ensured: list[tuple[str, str, dict]] = []
        self.calls: list[tuple[str, dict]] = []

    def ensure_graph(self, graph_id: str, *, kb_id: str, name: str, schema: dict) -> dict:
        self.ensured.append((graph_id, kb_id, schema))
        return {"graphId": graph_id, "kbId": kb_id, "name": name}

    def build_from_text(self, graph_id: str, **kwargs):
        self.calls.append((graph_id, kwargs))
        return {"graphId": graph_id}

    def build_from_records(self, graph_id: str, **kwargs):
        self.calls.append((graph_id, kwargs))
        return {"graphId": graph_id}


@pytest.fixture()
def fake(monkeypatch):
    service = _Service()
    monkeypatch.setattr(handlers, "get_service", lambda: service)
    return service


@pytest.mark.parametrize(
    "fn_name",
    [
        "build_task",
        "merge_task",
        "deprecate_doc_task",
        "export_task",
        "ontology_candidates_task",
        "ontology_validate_graph_task",
    ],
)
def test_native_tasks_accept_common_kb_id(fn_name: str) -> None:
    fn = getattr(tasks, fn_name).run
    assert "kb_id" in inspect.signature(fn).parameters


def test_build_task_accepts_model_id() -> None:
    assert "model_id" in inspect.signature(tasks.build_task.run).parameters


def test_tm_envelope_strips_protocol_fields_and_carries_model_id(fake):
    payload = json.dumps(
        {
            "body": {
                "graph_id": "graph-1",
                "kb_id": "kb-1",
                "doc_id": "doc-1",
                "text": "Alice 加入 Acme。",
                "llm": True,
                "model_id": "task-model",
                "schema": {"entityTypes": [{"type": "person"}]},
                "taskId": "task-1",
                "reqId": "req-1",
                "traceId": "trace-1",
                "taskStrategy": {"priority": 2},
                "apiName": "ikc_tm_graph_build",
                "category": "graph",
            },
            "task_id": "task-1",
            "req_id": "req-1",
            "trace_id": "trace-1",
        },
        ensure_ascii=False,
    )

    assert handlers.build(payload) == {"graphId": "graph-1"}
    assert fake.ensured == [
        ("graph-1", "kb-1", {"entityTypes": [{"type": "person"}]})
    ]
    assert fake.calls == [
        (
            "graph-1",
            {
                "text": "Alice 加入 Acme。",
                "file_id": "",
                "doc_id": "doc-1",
                "title": "",
                "llm": True,
                "constraints": None,
                "schema": {"entityTypes": [{"type": "person"}]},
                "model_id": "task-model",
            },
        )
    ]
    assert all(
        key not in fake.calls[0][1]
        for key in ("taskId", "reqId", "traceId", "taskStrategy", "apiName", "category")
    )


def test_native_flat_kwargs_keep_working(fake):
    assert handlers.build(
        graph_id="graph-2",
        entities=[{"name": "Alice", "type": "person"}],
        doc_id="doc-2",
        job_id="job-2",
    ) == {"graphId": "graph-2"}
    assert fake.ensured == []
    assert fake.store.jobs == [
        ("job-2", {"status": "success", "result": {"graphId": "graph-2"}})
    ]
