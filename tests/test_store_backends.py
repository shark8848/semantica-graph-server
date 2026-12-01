"""SQL 存储三后端（PostgreSQL / MySQL / SQLite）回归。

三后端共用的 SQL 路径、JSON 读写、upsert（ON CONFLICT / ON DUPLICATE KEY）、
LIKE 查询与作业表都要在同一条用例里跑一遍。
"""

from __future__ import annotations

import os
import uuid

import pytest

from graph_engine.config import Settings
from graph_engine.domain.ids import entity_id, relation_id
from graph_engine.domain.models import EntityRecord, GraphMeta, RelationRecord
from graph_engine.persistence import SqlGraphStore, create_store
from graph_engine.persistence.db import dialect_from_url

BACKENDS = [
    ("sqlite", os.environ.get("GRAPH_ENGINE_TEST_SQLITE_URL", "")),
    ("postgresql", os.environ.get("GRAPH_ENGINE_TEST_PG_URL", "")),
    ("mysql", os.environ.get("GRAPH_ENGINE_TEST_MYSQL_URL", "")),
]


@pytest.fixture(params=BACKENDS, ids=[item[0] for item in BACKENDS])
def store(request, tmp_path):
    backend, url = request.param
    if backend == "sqlite":
        url = f"sqlite:///{tmp_path / 'graph.db'}"
    elif not url:
        pytest.skip(f"{backend} test URL not configured")

    instance = SqlGraphStore(db_url=url)
    assert instance.backend == backend
    yield instance
    instance._conn.close()


def _new_graph(store: SqlGraphStore) -> GraphMeta:
    token = uuid.uuid4().hex[:12]
    meta = GraphMeta(
        graph_id=f"graph_{token}",
        name="三后端测试图",
        kb_id="kb_test",
        tenant_id=f"tenant_{token}",
        owner_id="user_test",
        schema={"entityTypes": [{"type": "person"}, {"type": "org"}]},
    )
    store.create_graph(meta)
    return meta


def test_graph_constraints_and_ontology_upsert(store: SqlGraphStore):
    meta = _new_graph(store)
    try:
        assert store.get_graph(meta.graph_id) == meta
        assert meta.graph_id in {item.graph_id for item in store.list_graphs(tenant_id=meta.tenant_id)}

        store.put_constraints(meta.graph_id, {"maxNodes": 10})
        assert store.put_constraints(meta.graph_id, {"maxNodes": 20}) == {"maxNodes": 20}
        assert store.get_constraints(meta.graph_id) == {"maxNodes": 20}

        store.put_ontology(
            meta.graph_id, ontology_id="onto_1", ontology_version=1, product={"v": 1}
        )
        store.put_ontology(
            meta.graph_id, ontology_id="onto_2", ontology_version=1, product={"v": 2}
        )
        items = store.list_ontologies(meta.graph_id)
        assert len(items) == 1
        assert items[0]["ontologyId"] == "onto_2"
        assert items[0]["graphSchema"] == {"v": 2}
        assert store.get_ontology(meta.graph_id, 1)["graphSchema"] == {"v": 2}
    finally:
        store.delete_graph(meta.graph_id)


def test_entity_relation_upsert_and_queries(store: SqlGraphStore):
    meta = _new_graph(store)
    gid = meta.graph_id
    alice_id = entity_id(gid, "person", "alice")
    acme_id = entity_id(gid, "org", "acme")
    rel_id = relation_id(gid, "works_at", alice_id, acme_id)
    try:
        alice = EntityRecord(
            entity_id=alice_id,
            graph_id=gid,
            entity_type="person",
            name="Alice",
            normalized_name="alice",
            doc_id="doc_1",
            properties={"age": 30},
            aliases=["Al"],
            evidence=[{"docId": "doc_1", "quote": "Alice"}],
        )
        acme = EntityRecord(
            entity_id=acme_id,
            graph_id=gid,
            entity_type="org",
            name="Acme",
            normalized_name="acme",
            doc_id="doc_1",
            evidence=[{"docId": "doc_1", "quote": "Acme"}],
        )
        store.upsert_entity(alice)
        store.upsert_entity(acme)

        updated = EntityRecord(
            entity_id=alice_id,
            graph_id=gid,
            entity_type="person",
            name="Alice Zhang",
            normalized_name="alice",
            doc_id="doc_2",
            properties={"age": 31},
            aliases=["Alice"],
            evidence=[{"docId": "doc_2", "quote": "Alice Zhang"}],
            confidence=0.9,
        )
        merged = store.upsert_entity(updated)
        assert merged.name == "Alice Zhang"
        assert store.get_entity(alice_id).properties == {"age": 31}
        assert set(store.get_entity(alice_id).aliases) == {"Al", "Alice"}
        assert len(store.get_entity(alice_id).evidence) == 2

        relation = RelationRecord(
            relation_id=rel_id,
            graph_id=gid,
            relation_type="works_at",
            source_entity_id=alice_id,
            target_entity_id=acme_id,
            doc_id="doc_1",
            properties={"since": 2020},
            evidence=[{"docId": "doc_1", "quote": "works at Acme"}],
        )
        store.upsert_relation(relation)
        store.upsert_relation(
            RelationRecord(
                relation_id=rel_id,
                graph_id=gid,
                relation_type="works_at",
                source_entity_id=alice_id,
                target_entity_id=acme_id,
                doc_id="doc_2",
                properties={"since": 2021},
                evidence=[{"docId": "doc_2", "quote": "still works at Acme"}],
                confidence=0.95,
            )
        )
        assert store.get_relation(rel_id).properties == {"since": 2021}
        assert len(store.get_relation(rel_id).evidence) == 2

        matches = store.list_entities(gid, name="lic")
        assert [item.entity_id for item in matches] == [alice_id]
        assert [item.relation_id for item in store.list_relations(gid)] == [rel_id]

        center, nodes, edges = store.neighbors(gid, alice_id, depth=1)
        assert center.entity_id == alice_id
        assert {item.entity_id for item in nodes} == {alice_id, acme_id}
        assert [item.relation_id for item in edges] == [rel_id]
        assert store.paths(gid, alice_id, acme_id)[0]["entityIds"] == [alice_id, acme_id]

        stat = store.stat(gid)
        assert stat["nodeCount"] == 2
        assert stat["edgeCount"] == 1
        assert len(store.export_lines(gid)) == 3

        deprecated = store.deprecate_doc_assets(gid, "doc_1", {f"person:alice"})
        assert deprecated == 1
        assert {item.entity_id for item in store.list_entities(gid)} == {alice_id}
    finally:
        store.delete_graph(gid)


def test_jobs_crud(store: SqlGraphStore):
    meta = _new_graph(store)
    job_id = f"job_{uuid.uuid4().hex[:12]}"
    try:
        store.create_job(job_id, meta.graph_id, "build_graph", {"kbId": "kb_test"})
        assert store.get_job(job_id)["status"] == "pending"
        store.update_job(job_id, status="succeeded", result={"nodeCount": 1})
        job = store.get_job(job_id)
        assert job["status"] == "succeeded"
        assert job["result"] == {"nodeCount": 1}
        assert job_id in {item["jobId"] for item in store.list_jobs(graph_id=meta.graph_id, limit=10)}
    finally:
        store.delete_graph(meta.graph_id)


def test_dialect_from_url():
    assert dialect_from_url("postgres://u@h/db") == "postgresql"
    assert dialect_from_url("postgresql+psycopg://u@h/db") == "postgresql"
    assert dialect_from_url("mysql+pymysql://u@h/db") == "mysql"
    assert dialect_from_url("sqlite:////tmp/x.db") == "sqlite"


def test_backend_infers_from_db_url(monkeypatch):
    monkeypatch.delenv("GRAPH_ENGINE_STORE_BACKEND", raising=False)
    monkeypatch.setenv("GRAPH_ENGINE_DB_URL", "postgresql://u:p@127.0.0.1:5432/graph")
    assert Settings().resolved_store_backend == "postgresql"
    monkeypatch.setenv("GRAPH_ENGINE_STORE_BACKEND", "mysql")
    assert Settings().resolved_store_backend == "mysql"


def test_factory_builds_network_sql_backend(monkeypatch, tmp_path):
    url = os.environ.get("GRAPH_ENGINE_TEST_MYSQL_URL")
    if not url:
        pytest.skip("GRAPH_ENGINE_TEST_MYSQL_URL not configured")
    monkeypatch.setenv("GRAPH_ENGINE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GRAPH_ENGINE_STORE_BACKEND", "mysql")
    monkeypatch.setenv("GRAPH_ENGINE_DB_URL", url)
    store = create_store()
    try:
        assert store.backend == "mysql"
    finally:
        store._conn.close()
