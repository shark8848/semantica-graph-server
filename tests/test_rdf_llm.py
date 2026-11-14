"""RDF/SPARQL 视图与 LLM 建图增强测试：service 层 + 适配层门控/合并语义。"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from graph_engine.application.service import GraphEngineService
from graph_engine.adapters import llm as llm_adapter
from graph_engine.errors import InvalidParamsError, NotFoundError
from graph_engine.persistence.sqlite_store import SqliteGraphStore

SCHEMA = {
    "entityTypes": [{"type": "person"}, {"type": "org"}, {"type": "concept"}],
    "relationTypes": [{"type": "works_at", "sourceTypes": ["person"], "targetTypes": ["org"]}],
}


@pytest.fixture()
def store(tmp_path):
    return SqliteGraphStore(str(tmp_path / "test.db"))


@pytest.fixture()
def svc(store):
    return GraphEngineService(store)


def _create(svc):
    return svc.create_graph(name="RDF 测试图", kb_id="kb_rdf_1", schema=SCHEMA)


def _build_working_graph(svc):
    gid = _create(svc)["graphId"]
    svc.build_from_records(
        gid,
        entities=[
            {"name": "Alice", "type": "person", "docId": "doc1", "properties": {"age": 30}},
            {"name": "Acme", "type": "org", "docId": "doc1"},
        ],
    )
    store = svc.store
    alice = next(e for e in store.list_entities(gid) if e.name == "Alice")
    acme = next(e for e in store.list_entities(gid) if e.name == "Acme")
    svc.build_from_records(
        gid,
        relations=[
            {
                "type": "works_at",
                "sourceEntityId": alice.entity_id,
                "targetEntityId": acme.entity_id,
                "docId": "doc1",
            }
        ],
    )
    return gid


# ---------- RDF 导出 ----------


def test_export_rdf_formats(svc):
    gid = _build_working_graph(svc)
    for fmt, marker in (
        ("turtle", "<urn:ge:entity:"),
        ("ttl", "<urn:ge:entity:"),
        ("nt", " <urn:ge:kg#entityType> "),
        ("nq", "<urn:ge:relation:"),
        ("rdfxml", "urn:ge:kg#Entity"),
    ):
        out = svc.export(gid, format=fmt)
        assert out["graphId"] == gid
        assert out["format"] == ("turtle" if fmt == "ttl" else fmt)
        assert out["total"] == 3
        assert marker in out["content"]
    with pytest.raises(InvalidParamsError) as exc:
        svc.export(gid, format="csv")
    assert exc.value.code == "200001"


def test_export_rdf_missing_graph(svc):
    with pytest.raises(NotFoundError):
        svc.export("graph_nope", format="turtle")


# ---------- SPARQL ----------


def test_sparql_select_ask_construct(svc):
    gid = _build_working_graph(svc)
    entities = svc.sparql(gid, query="SELECT ?e WHERE { ?e a <urn:ge:kg#Entity> }")
    assert entities["variables"] == ["e"]
    assert len(entities["bindings"]) == 2
    assert entities["bindings"][0]["e"]["type"] == "uri"

    relations = svc.sparql(
        gid,
        query="SELECT ?src ?dst WHERE { ?r <urn:ge:kg#source> ?src ; <urn:ge:kg#target> ?dst }",
    )
    assert len(relations["bindings"]) == 1
    assert relations["bindings"][0]["src"]["value"].startswith("urn:ge:entity:")

    ask = svc.sparql(
        gid,
        query="ASK { ?e <urn:ge:kg#name> \"Alice\" }",
    )
    assert ask["metadata"].get("boolean") is True

    construct = svc.sparql(gid, query="CONSTRUCT { ?s a <urn:ge:kg#Entity> } WHERE { ?s a <urn:ge:kg#Entity> }")
    assert construct["metadata"].get("result_format") == "construct"
    assert len(construct.get("triples", [])) >= 2


def test_sparql_limit_and_errors(svc):
    gid = _build_working_graph(svc)
    limited = svc.sparql(gid, query="SELECT ?e WHERE { ?e a <urn:ge:kg#Entity> }", limit=1)
    assert len(limited["bindings"]) == 1
    with pytest.raises(InvalidParamsError) as exc:
        svc.sparql(gid, query="   ")
    assert exc.value.field == "query"
    with pytest.raises(InvalidParamsError) as exc:
        svc.sparql(gid, query="SELECT nope")
    assert exc.value.field == "query"
    with pytest.raises(NotFoundError):
        svc.sparql("graph_nope", query="SELECT ?e WHERE { ?s ?p ?o }")


# ---------- SPARQL 护栏：白名单 / 分页 / 超时 ----------


def test_sparql_whitelist_rejects_non_readonly(svc):
    gid = _build_working_graph(svc)
    for query in (
        "INSERT DATA { <urn:a> <urn:b> <urn:c> }",
        "DELETE WHERE { ?s ?p ?o }",
        "CLEAR ALL",
        "BASE <urn:ge:kg#> INSERT DATA { <urn:a> <urn:b> <urn:c> }",
    ):
        with pytest.raises(InvalidParamsError) as exc:
            svc.sparql(gid, query=query)
        assert exc.value.field == "query"


def test_sparql_allows_comments_and_prologue(svc):
    gid = _build_working_graph(svc)
    out = svc.sparql(
        gid,
        query="# 图内实体清单\nPREFIX kg: <urn:ge:kg#>\nSELECT ?e WHERE { ?e a kg:Entity }",
    )
    assert len(out["bindings"]) == 2
    # 白名单识别不得被字符串字面量内的关键字/注释符干扰
    quoted = svc.sparql(
        gid,
        query='SELECT ?e WHERE { ?e <urn:ge:kg#name> "SELECT INSERT#x" }',
    )
    assert quoted["bindings"] == []


def test_sparql_default_row_cap_and_clamping(svc, monkeypatch):
    gid = _create(svc)["graphId"]
    svc.build_from_records(
        gid,
        entities=[{"name": f"n{i}", "type": "person", "docId": "d"} for i in range(30)],
    )
    monkeypatch.setenv("GRAPH_ENGINE_SPARQL_MAX_ROWS", "5")
    out = svc.sparql(gid, query="SELECT ?e WHERE { ?e a <urn:ge:kg#Entity> }")
    assert len(out["bindings"]) == 5
    assert out["truncated"] is True
    assert out["rowLimit"] == 5
    # 调用方 limit 超过硬性上限时按上限夹紧并标记截断
    clamped = svc.sparql(gid, query="SELECT ?e WHERE { ?e a <urn:ge:kg#Entity> }", limit=10)
    assert len(clamped["bindings"]) == 5
    assert clamped["truncated"] is True


def test_sparql_construct_row_cap(svc, monkeypatch):
    gid = _build_working_graph(svc)
    monkeypatch.setenv("GRAPH_ENGINE_SPARQL_MAX_ROWS", "2")
    out = svc.sparql(gid, query="CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }")
    assert len(out["triples"]) == 2
    assert out["truncated"] is True


def test_sparql_timeout_guard(svc, monkeypatch):
    import graph_engine.adapters.rdf as rdf_adapter

    gid = _build_working_graph(svc)
    monkeypatch.setattr(rdf_adapter, "_now", lambda: 1e18)
    with pytest.raises(InvalidParamsError) as exc:
        svc.sparql(gid, query="SELECT ?e WHERE { ?e a <urn:ge:kg#Entity> }")
    assert "超时" in exc.value.reason


# ---------- LLM 建图增强 ----------


class _FakeProvider:
    def is_available(self) -> bool:
        return True

    def generate(self, prompt: str, **kwargs) -> str:
        assert '"entityTypes"' in prompt
        return (
            '{"entities": [{"name": "Alice", "type": "person", "confidence": 0.98}, '
            '{"name": "Acme", "type": "org", "confidence": 0.99}]}'
        )


class _FakeLLMExtraction:
    """不触发网络：provider 返回按 graphSchema 抽取的实体 JSON。"""

    def __init__(self, *args, **kwargs) -> None:
        self.provider = _FakeProvider()


def test_task_lineage_headers_absent_without_active_task(monkeypatch):
    import celery

    monkeypatch.setattr(celery, "current_app", SimpleNamespace(current_task=None))

    assert llm_adapter._task_lineage_headers() == {}


def test_task_lineage_headers_follow_active_task(monkeypatch):
    import celery

    request = SimpleNamespace(id="graph-task-1", root_id="graph-root-1")
    monkeypatch.setattr(
        celery,
        "current_app",
        SimpleNamespace(current_task=SimpleNamespace(request=request)),
    )

    headers = llm_adapter._task_lineage_headers()

    assert headers["X-IKC-Parent-Task-Id"] == "graph-task-1"
    assert headers["X-IKC-Root-Task-Id"] == "graph-root-1"


def test_extractor_injects_and_replaces_lineage_headers(monkeypatch):
    import celery
    import semantica.semantic_extract as sem_extract

    class _Client:
        def __init__(self, headers=None) -> None:
            self._custom_headers = dict(headers or {})

        def with_options(self, *, set_default_headers):
            return _Client(set_default_headers)

    class _Provider:
        def __init__(self) -> None:
            self.client = _Client(
                {"X-Keep": "1", "X-IKC-Parent-Task-Id": "stale-task"}
            )

    class _Extraction:
        def __init__(self, *args, **kwargs) -> None:
            self.provider = _Provider()

    request = SimpleNamespace(id="graph-task-2", root_id="graph-root-2")
    monkeypatch.setattr(celery, "current_app", SimpleNamespace(current_task=SimpleNamespace(request=request)))
    monkeypatch.setattr(sem_extract, "LLMExtraction", _Extraction)

    extraction = llm_adapter._extractor(provider="openai", model="m", api_key="k")
    headers = extraction.provider.client._custom_headers

    assert headers["X-Keep"] == "1"
    assert headers["X-IKC-Parent-Task-Id"] == "graph-task-2"
    assert headers["X-IKC-Root-Task-Id"] == "graph-root-2"


class _OpenSchemaProvider:
    """开放 schema：实体回证 + 原文谓词关系。"""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def is_available(self) -> bool:
        return True

    def generate(self, prompt: str, **kwargs) -> str:
        self.prompts.append(prompt)
        if "entity extractor" in prompt:
            return json.dumps(
                {
                    "entities": [
                        {
                            "name": "张三",
                            "type": "人员",
                            "aliases": ["小张"],
                            "evidence": "张三负责星火项目",
                            "confidence": 0.95,
                        },
                        {
                            "name": "星火项目",
                            "type": "项目",
                            "evidence": "张三负责星火项目",
                            "confidence": 0.96,
                        },
                    ]
                },
                ensure_ascii=False,
            )
        return json.dumps(
            {
                "relations": [
                    {
                        "source": "张三",
                        "target": "星火项目",
                        "type": "负责",
                        "predicate": "负责",
                        "evidence": "张三负责星火项目",
                        "confidence": 0.9,
                    }
                ]
            },
            ensure_ascii=False,
        )


def test_llm_gated_off_by_default(svc, monkeypatch):
    monkeypatch.delenv("GRAPH_ENGINE_LLM_ENHANCE", raising=False)
    monkeypatch.delenv("GRAPH_ENGINE_LLM_PROVIDER", raising=False)
    gid = _create(svc)["graphId"]
    result = svc.build_from_text(gid, text="甲说「Acme」很强。", doc_id="d1")
    assert "llm" not in result
    result_on = svc.build_from_text(gid, text="甲说「Acme」很强。", doc_id="d2", llm=True)
    assert result_on["llm"]["enabled"] is False
    assert "未配置" in result_on["llm"]["reason"]


def test_llm_enhance_merges_entities(svc, monkeypatch):
    import semantica.semantic_extract as sem_extract

    monkeypatch.setattr(sem_extract, "LLMExtraction", _FakeLLMExtraction)
    monkeypatch.setenv("GRAPH_ENGINE_LLM_PROVIDER", "openai")
    gid = _create(svc)["graphId"]
    result = svc.build_from_text(
        gid,
        text="Alice 加入「Acme」公司。",
        doc_id="doc1",
        title="Alice 入职记录",
        llm=True,
    )
    assert result["llm"]["enabled"] is True
    assert result["llm"]["located"] >= 1
    entities = svc.store.list_entities(gid)
    by_name = {e.name: e for e in entities}
    # LLM 按 graphSchema 返回 Alice/person、Acme/org；标题未作为实体返回，不落库
    assert by_name["Alice"].entity_type == "person"
    assert by_name["Alice"].confidence == pytest.approx(0.98)
    assert by_name["Acme"].entity_type == "org"
    assert by_name["Acme"].confidence == pytest.approx(0.99)
    assert "Alice 入职记录" not in by_name


def test_open_schema_llm_lands_typed_entities_and_predicate_relation(svc, monkeypatch):
    provider = _OpenSchemaProvider()
    monkeypatch.setattr(llm_adapter, "_extractor", lambda **kwargs: SimpleNamespace(provider=provider))
    monkeypatch.setenv("GRAPH_ENGINE_LLM_PROVIDER", "openai")
    gid = svc.create_graph(name="开放抽取图", kb_id="kb_open", schema={})["graphId"]

    result = svc.build_from_text(
        gid,
        text="张三负责星火项目。",
        doc_id="doc-open",
        title="项目说明",
        llm=True,
    )

    assert result["llm"]["enabled"] is True
    assert result["llm"]["openSchema"] is True
    assert any('"openSchema": true' in prompt for prompt in provider.prompts)

    by_name = {item.name: item for item in svc.store.list_entities(gid)}
    assert set(by_name) == {"张三", "星火项目"}
    assert by_name["张三"].entity_type == "人员"
    assert by_name["张三"].aliases == ["小张"]
    assert by_name["张三"].evidence[0]["snippet"] == "张三负责星火项目"
    assert by_name["星火项目"].entity_type == "项目"

    edge = next(iter(svc.list_edges(gid)["items"]))
    assert edge["type"] == "负责"
    assert edge["properties"]["weak"] is False
    assert edge["properties"]["predicate"] == "负责"
    assert edge["evidence"][0]["snippet"] == "张三负责星火项目"
    assert edge["confidence"] == pytest.approx(0.855)


def test_open_schema_llm_drops_entity_without_name_in_evidence(monkeypatch):
    class _Provider:
        def is_available(self) -> bool:
            return True

        def generate(self, prompt: str, **kwargs) -> str:
            return json.dumps(
                {
                    "entities": [
                        {
                            "name": "张三",
                            "type": "人员",
                            "evidence": "负责星火项目",
                            "confidence": 0.95,
                        },
                        {
                            "name": "星火项目",
                            "type": "项目",
                            "evidence": "张三负责星火项目",
                            "confidence": 0.96,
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
    candidates = [{"name": "张三", "type": "concept", "docId": "d1"}]
    enhanced, meta = llm_adapter.enhance_text_entities(
        "张三负责星火项目。", candidates, schema={}, provider="openai"
    )

    assert [item["name"] for item in enhanced] == ["星火项目"]
    assert meta["openSchema"] is True
    assert meta["evidenceDropped"] == 1


def test_task_model_id_precedes_engine_default(svc, monkeypatch):
    seen: list[str] = []

    def _fake_enhance(text, candidates, **kwargs):
        seen.append(kwargs.get("model") or "")
        return candidates, {"enabled": True, "model": kwargs.get("model") or ""}

    monkeypatch.setattr("graph_engine.application.service.adapters.enhance_text_entities", _fake_enhance)
    gid = _create(svc)["graphId"]

    svc.build_from_text(gid, text="Alice 加入 Acme。", doc_id="d1", llm=True, model_id="task-model")
    svc.build_from_text(gid, text="Bob 加入 Acme。", doc_id="d2", llm=True, model_id="")

    assert seen == ["task-model", ""]


def test_ensure_graph_is_idempotent_for_first_tm_build(svc):
    first = svc.ensure_graph("graph_first", kb_id="kb-first", schema={})
    second = svc.ensure_graph("graph_first", kb_id="kb-first", schema={})
    assert first["graphId"] == second["graphId"] == "graph_first"
    assert second["kbId"] == "kb-first"


def test_llm_adapter_degrades_when_span_missing(monkeypatch):
    monkeypatch.setenv("GRAPH_ENGINE_LLM_PROVIDER", "openai")
    candidates = [{"name": "标题词", "type": "concept", "docId": "d1"}]
    enhanced, meta = llm_adapter.enhance_text_entities("正文没有任何候选词。", candidates)
    assert meta["enabled"] is True
    assert meta["located"] == 0
    assert enhanced == candidates


def test_initial_entity_type_rejects_structural_labels():
    schema = {"entityTypes": [{"type": "产品"}, {"type": "营销场景"}]}
    assert llm_adapter.initial_entity_type("产品", schema) == "产品"
    assert llm_adapter.initial_entity_type("营销场景", schema) == "营销场景"
    assert llm_adapter.initial_entity_type("文档编号", schema) == ""
    assert llm_adapter.initial_entity_type("第一章 总则", schema) == ""


# ---------- 五面接口：RDF/SPARQL ----------


def test_sparql_http_export_and_query(svc):
    from fastapi.testclient import TestClient

    from graph_engine.interfaces.http_app import create_app

    client = TestClient(create_app(svc))
    resp = client.post(
        "/api/v1/graph/graphs",
        json={"name": "HTTP RDF 图", "kbId": "kb_rdf_http", "graphSchema": SCHEMA},
    )
    assert resp.json()["errCode"] == "0"
    gid = resp.json()["data"]["graphId"]
    client.post(
        f"/api/v1/graph/graphs/{gid}/build",
        json={"entities": [{"name": "Alice", "type": "person"}, {"name": "Acme", "type": "org"}], "docId": "d1"},
    )
    assert client.get(f"/api/v1/graph/graphs/{gid}/export?format=turtle").json()["data"]["format"] == "turtle"
    out = client.post(f"/api/v1/graph/graphs/{gid}/sparql", json={"query": "SELECT ?e WHERE { ?e a <urn:ge:kg#Entity> }"})
    assert out.json()["errCode"] == "0"
    assert len(out.json()["data"]["bindings"]) == 2
    missing = client.post("/api/v1/graph/graphs/nope/sparql", json={"query": "SELECT ?e WHERE { ?s ?p ?o }"})
    assert missing.json()["errCode"] == "200404"


def test_sparql_grpc(svc):
    from graph_engine.interfaces.grpc_server import build_grpc_server, grpc_client

    gid = _build_working_graph(svc)
    server = build_grpc_server(svc)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        client = grpc_client("127.0.0.1", port)
        resp = client("Sparql", {"graphId": gid, "query": "SELECT ?r WHERE { ?r a <urn:ge:kg#Relation> }"})
        assert resp["errCode"] == "0"
        assert len(resp["data"]["bindings"]) == 1
    finally:
        server.stop(0)


def test_sparql_mcp(svc):
    from graph_engine.interfaces.mcp_server import _handle_request, _tool_handlers

    gid = _build_working_graph(svc)
    handlers = _tool_handlers(svc)
    resp = _handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "graph_sparql",
                "arguments": {"graphId": gid, "query": "SELECT ?e WHERE { ?e a <urn:ge:kg#Entity> }"},
            },
        },
        handlers,
    )
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert len(payload["bindings"]) == 2
    assert payload["query"].startswith("SELECT")


def test_sparql_cli(svc):
    from typer.testing import CliRunner

    from graph_engine.interfaces import cli

    cli._service = svc
    gid = _build_working_graph(svc)
    runner = CliRunner()
    result = runner.invoke(
        cli.app,
        ["sparql", gid, "--query", "SELECT ?s WHERE { ?s a <urn:ge:kg#Relation> }"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["graphId"] == gid
    assert len(payload["bindings"]) == 1
