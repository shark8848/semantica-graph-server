"""P1 实体归一：别名合并、类型冲突消解与跨构建身份复用。"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from graph_engine.adapters import llm as llm_adapter
from graph_engine.application.service import GraphEngineService
from graph_engine.domain.entity_resolution import resolve_entity_candidates
from graph_engine.domain.ids import entity_id, normalize_name
from graph_engine.persistence.sqlite_store import SqliteGraphStore


@pytest.fixture()
def svc(tmp_path):
    return GraphEngineService(SqliteGraphStore(str(tmp_path / "resolution.db")))


def test_resolve_entities_merges_alias_cluster_and_prefers_specific_type():
    entities = [
        {
            "name": "小张",
            "type": "concept",
            "confidence": 0.8,
            "aliases": ["张三"],
            "docId": "d1",
            "evidence": [{"docId": "d1", "snippet": "小张负责星火项目"}],
        },
        {
            "name": "张三",
            "type": "人员",
            "confidence": 0.9,
            "docId": "d1",
            "evidence": [{"docId": "d1", "snippet": "张三负责星火项目"}],
        },
    ]

    resolved, stats = resolve_entity_candidates(entities)

    assert len(resolved) == 1
    assert resolved[0]["name"] == "张三"
    assert resolved[0]["type"] == "人员"
    assert resolved[0]["aliases"] == ["小张"]
    assert resolved[0]["confidence"] == pytest.approx(0.9)
    assert len(resolved[0]["evidence"]) == 2
    assert stats == {"merged": 1, "typeConflicts": 1}


def test_build_from_text_merges_llm_alias_variants(svc, monkeypatch):
    class _Provider:
        def is_available(self) -> bool:
            return True

        def generate(self, prompt: str, **kwargs) -> str:
            if "relation extractor" in prompt:
                return '{"relations":[]}'
            return json.dumps(
                {
                    "entities": [
                        {
                            "name": "张三",
                            "type": "人员",
                            "aliases": ["小张"],
                            "evidence": "张三负责星火项目",
                            "confidence": 0.9,
                        },
                        {
                            "name": "小张",
                            "type": "员工",
                            "aliases": ["张三"],
                            "evidence": "小张也负责星火项目",
                            "confidence": 0.8,
                        },
                    ]
                },
                ensure_ascii=False,
            )

    monkeypatch.setattr(
        llm_adapter,
        "_extractor",
        lambda **kwargs: SimpleNamespace(provider=_Provider()),
    )
    monkeypatch.setenv("GRAPH_ENGINE_LLM_PROVIDER", "openai")
    gid = svc.create_graph(name="P1 文本归一", kb_id="kb_p1_text", schema={})["graphId"]

    result = svc.build_from_text(
        gid,
        text="张三负责星火项目。小张也负责星火项目。",
        doc_id="d1",
        title="项目说明",
        llm=True,
    )

    nodes = svc.store.list_entities(gid)
    assert len(nodes) == 1
    assert nodes[0].name == "张三"
    assert nodes[0].entity_type == "人员"
    assert nodes[0].aliases == ["小张"]
    assert result["resolution"]["merged"] == 1


def test_existing_entity_id_is_reused_when_type_changes(svc):
    gid = svc.create_graph(name="P1 类型变更", kb_id="kb_p1_type", schema={})["graphId"]
    first = svc.build_from_records(
        gid,
        entities=[{"name": "张三", "type": "人员", "docId": "d1"}],
        doc_id="d1",
    )
    first_id = first["entities"][0]["entityId"]

    second = svc.build_from_records(
        gid,
        entities=[{"name": "张三", "type": "员工", "docId": "d2"}],
        doc_id="d2",
    )

    nodes = svc.store.list_entities(gid)
    assert len(nodes) == 1
    assert nodes[0].entity_id == first_id
    assert nodes[0].entity_type == "员工"
    assert second["entities"][0]["entityId"] == first_id
    assert second["resolution"]["reused"] == 1
    assert second["resolution"]["typeChanges"] == 1


def test_existing_alias_reuses_identity_and_remaps_relation_endpoint(svc):
    gid = svc.create_graph(name="P1 别名复用", kb_id="kb_p1_alias", schema={})["graphId"]
    first = svc.build_from_records(
        gid,
        entities=[{"name": "张三", "type": "人员", "docId": "d1"}],
        doc_id="d1",
    )
    existing_id = first["entities"][0]["entityId"]
    project_id = entity_id(gid, "项目", normalize_name("星火项目"))

    svc.build_from_records(
        gid,
        entities=[
            {"name": "小张", "type": "人员", "aliases": ["张三"], "docId": "d2"},
            {"name": "星火项目", "type": "项目", "docId": "d2"},
        ],
        relations=[
            {
                "type": "负责",
                "sourceEntityId": entity_id(gid, "人员", normalize_name("小张")),
                "targetEntityId": project_id,
                "docId": "d2",
            }
        ],
        doc_id="d2",
    )

    nodes = {item.name: item for item in svc.store.list_entities(gid)}
    assert set(nodes) == {"张三", "星火项目"}
    assert nodes["张三"].entity_id == existing_id
    assert nodes["张三"].aliases == ["小张"]
    edge = svc.store.list_relations(gid)[0]
    assert edge.source_entity_id == existing_id
    assert edge.target_entity_id == project_id


def test_open_relation_resolves_alias_endpoint_and_alias_evidence(monkeypatch):
    from graph_engine.adapters import relations as relations_adapter

    class _Provider:
        def is_available(self) -> bool:
            return True

        def generate(self, prompt: str, **kwargs) -> str:
            return (
                '{"relations":[{"source":"小张","target":"星火项目","type":"负责",'
                '"predicate":"负责","evidence":"小张负责星火项目","confidence":0.9}]}'
            )

    monkeypatch.setattr(
        llm_adapter,
        "_extractor",
        lambda **kwargs: SimpleNamespace(provider=_Provider()),
    )
    monkeypatch.setattr(relations_adapter, "_semantica_pairs", lambda *args, **kwargs: {})

    result = relations_adapter.extract_text_relations(
        "小张负责星火项目。",
        [
            {"name": "张三", "type": "人员", "aliases": ["小张"], "docId": "doc1"},
            {"name": "星火项目", "type": "项目", "docId": "doc1"},
        ],
        schema={},
        graph_id_value="graph_alias",
        doc_id="doc1",
        llm=True,
        provider="openai",
    )

    assert len(result) == 1
    assert result[0]["type"] == "负责"
    assert result[0]["properties"]["weak"] is False
    assert result[0]["evidence"][0]["snippet"] == "小张负责星火项目"
