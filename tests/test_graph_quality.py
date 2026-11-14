"""P3：跨文档一致性审计与 gold set 回归。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from graph_engine.application.service import GraphEngineService
from graph_engine.domain.ids import entity_id
from graph_engine.persistence.sqlite_store import SqliteGraphStore


@pytest.fixture()
def store(tmp_path):
    return SqliteGraphStore(str(tmp_path / "test.db"))


@pytest.fixture()
def svc(store):
    return GraphEngineService(store)


def _gold() -> dict:
    path = Path(__file__).parent / "fixtures" / "open_schema_gold.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_cross_document_audit_tracks_shared_evidence(svc):
    gid = svc.create_graph(name="跨文档图", kb_id="kb_cross_doc")["graphId"]
    alice = entity_id(gid, "person", "alice")
    acme = entity_id(gid, "org", "acme")
    for doc_id in ("doc1", "doc2"):
        svc.build_from_records(
            gid,
            entities=[
                {"name": "Alice", "type": "person", "docId": doc_id},
                {"name": "Acme", "type": "org", "docId": doc_id},
            ],
            relations=[
                {
                    "type": "works_at",
                    "sourceEntityId": alice,
                    "targetEntityId": acme,
                    "docId": doc_id,
                }
            ],
            doc_id=doc_id,
        )

    report = svc.evaluate_graph_quality(gid)
    consistency = report["consistency"]
    assert consistency["consistent"] is True
    assert consistency["documentCount"] == 2
    assert consistency["multiDocumentEntities"] == 2
    assert consistency["entitiesWithoutDocument"] == 0
    assert consistency["relationsWithoutDocument"] == 0


def test_duplicate_identity_blocks_soft_schema_publication(svc):
    gid = svc.create_graph(name="冲突图", kb_id="kb_cross_doc_conflict")["graphId"]
    svc.build_from_records(
        gid,
        entities=[
            {
                "entityId": "e_alice",
                "name": "Alice",
                "type": "person",
                "aliases": ["A"],
                "docId": "doc1",
            }
        ],
        doc_id="doc1",
    )
    svc.build_from_records(
        gid,
        entities=[
            {
                "entityId": "e_bob",
                "name": "Bob",
                "type": "person",
                "aliases": ["A"],
                "docId": "doc2",
            }
        ],
        doc_id="doc2",
    )

    consistency = svc.evaluate_graph_quality(gid)["consistency"]
    duplicate = next(item for item in consistency["issues"] if item["code"] == "duplicate_identity")
    assert duplicate["keys"] == ["a"]
    assert duplicate["entityIds"] == ["e_alice", "e_bob"]

    soft = svc.generate_ontology_candidates(gid, max_classes=10)["softSchema"]
    assert soft["publishable"] is False
    assert "duplicate_identity" in {item["code"] for item in soft["blockers"]}
    assert soft["consistency"]["consistent"] is False


def test_cross_document_audit_reports_dangling_relation_endpoint(svc):
    gid = svc.create_graph(name="悬空图", kb_id="kb_cross_doc_dangling")["graphId"]
    svc.build_from_records(
        gid,
        entities=[{"entityId": "e_alice", "name": "Alice", "type": "person", "docId": "doc1"}],
        relations=[
            {
                "sourceEntityId": "e_alice",
                "targetEntityId": "e_missing",
                "type": "works_at",
                "docId": "doc1",
            }
        ],
        doc_id="doc1",
    )

    consistency = svc.evaluate_graph_quality(gid)["consistency"]
    issue = next(item for item in consistency["issues"] if item["code"] == "dangling_relation_endpoint")
    assert issue["missingEntityIds"] == ["e_missing"]
    assert consistency["issueCounts"]["dangling_relation_endpoint"] == 1


def test_gold_set_reports_entity_and_relation_metrics(svc):
    gid = svc.create_graph(name="gold 图", kb_id="kb_gold")["graphId"]
    alice = entity_id(gid, "person", "alice")
    acme = entity_id(gid, "org", "acme")
    svc.build_from_records(
        gid,
        entities=[
            {"name": "Alice", "type": "person", "aliases": ["A. Lee"], "docId": "doc1"},
            {"name": "Acme", "type": "org", "docId": "doc1"},
        ],
        relations=[
            {
                "sourceEntityId": alice,
                "targetEntityId": acme,
                "type": "works_at",
                "docId": "doc1",
            }
        ],
        doc_id="doc1",
    )

    gold = svc.evaluate_graph_quality(gid, gold=_gold())["gold"]
    assert gold["entity"]["expected"] == 3
    assert gold["entity"]["actual"] == 2
    assert gold["entity"]["matched"] == 2
    assert gold["entity"]["precision"] == 1.0
    assert gold["entity"]["recall"] == 0.6667
    assert gold["entity"]["f1"] == 0.8
    assert gold["entity"]["typeAccuracy"] == 1.0
    assert [item["name"] for item in gold["missingEntities"]] == ["Bob"]
    assert gold["relation"]["expected"] == 2
    assert gold["relation"]["actuallyMatched"] == 1
    assert gold["relation"]["precision"] == 1.0
    assert gold["relation"]["recall"] == 0.5


def test_gold_set_reports_type_mismatch_and_extra_entity(svc):
    gid = svc.create_graph(name="gold 类型图", kb_id="kb_gold_type")["graphId"]
    svc.build_from_records(
        gid,
        entities=[
            {"name": "Alice", "type": "person", "docId": "doc1"},
            {"name": "Acme", "type": "org", "docId": "doc1"},
            {"name": "Carol", "type": "person", "docId": "doc1"},
        ],
        doc_id="doc1",
    )
    gold_payload = {
        "entities": [
            {"name": "Alice", "type": "org"},
            {"name": "Acme", "type": "org"},
        ],
        "relations": [],
    }

    gold = svc.evaluate_graph_quality(gid, gold=gold_payload)["gold"]
    assert gold["entity"]["precision"] == 0.6667
    assert gold["entity"]["recall"] == 1.0
    assert gold["entity"]["typeAccuracy"] == 0.5
    assert gold["typeMismatches"][0]["name"] == "Alice"
    assert [item["name"] for item in gold["extraEntities"]] == ["Carol"]
