from __future__ import annotations

import importlib

import yaml
from celery import Task
from ikc_sdk.core.queues import GRAPH_ENGINE_TASK_NAMES, QUEUE_GRAPH_ENGINE

from graph_engine.celery_tasks import MANIFEST_PATH


def test_registrar_manifest_matches_task_package_contract():
    data = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))
    tasks = data["tasks"]

    assert {item["task_name"] for item in tasks} == set(GRAPH_ENGINE_TASK_NAMES)
    for item in tasks:
        assert item["queue"] == QUEUE_GRAPH_ENGINE
        assert item["bind"] is False
        module = importlib.import_module(item["module"])
        fn = getattr(module, item["function"])
        assert callable(fn)
        assert not isinstance(fn, Task)
