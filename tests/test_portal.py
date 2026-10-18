"""Explorer 门户：上游前端静态产物、图数据投影与显式图谱切换。"""

from __future__ import annotations

import os
from pathlib import Path

import httpx2
import pytest
import semantica

from graph_engine.application.service import GraphEngineService
from graph_engine.domain.ids import entity_id
from graph_engine.interfaces.portal_app import build_explorer_session, create_portal_app
from graph_engine.persistence.sqlite_store import SqliteGraphStore


def _service(tmp_path) -> GraphEngineService:
    return GraphEngineService(SqliteGraphStore(str(tmp_path / "portal.db")))


@pytest.mark.asyncio
async def test_portal_serves_explorer_and_engine_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTICA_ALLOW_ANONYMOUS", "true")
    service = _service(tmp_path)
    graph = service.create_graph(name="门户图", kb_id="kb_portal", schema={})
    gid = graph["graphId"]
    service.build_from_records(
        gid,
        entities=[
            {"name": "Alice", "type": "person"},
            {"name": "Acme", "type": "org"},
        ],
        relations=[
            {
                "type": "works_at",
                "source": entity_id(gid, "person", "alice"),
                "target": entity_id(gid, "org", "acme"),
            }
        ],
    )

    session, info = build_explorer_session(service, gid)
    assert info["graphId"] == gid
    assert session.get_stats()["node_count"] == 2
    nodes, total = session.get_nodes(limit=100)
    assert total == 2
    assert {node["content"] for node in nodes} == {"Alice", "Acme"}
    alice = next(node for node in nodes if node["content"] == "Alice")
    assert alice["properties"]["confidence"] == 1.0
    edges, edge_total = session.get_edges(limit=100)
    assert edge_total == 1
    assert edges[0]["type"] == "works_at"
    assert session.search("Alice", limit=10)[0]["node"]["content"] == "Alice"

    index_path = Path(semantica.__file__).parent / "static" / "index.html"
    assert "Semantica Knowledge Explorer" in index_path.read_text(encoding="utf-8")

    app = create_portal_app(service=service, graph_id=gid)
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://portal") as client:
        assert (await client.get("/api/health")).json() == {"status": "ok"}
        portal_info = (await client.get("/api/portal/info")).json()
        assert portal_info["graphId"] == gid
        assert portal_info["availableGraphs"][0]["graphId"] == gid

        index = await client.get("/")
        assert index.status_code == 200
        assert '<script src="/portal-i18n.js"></script>' in index.text

        spa = await client.get("/graph")
        assert spa.status_code == 200
        assert '<script src="/portal-i18n.js"></script>' in spa.text

        script = await client.get("/portal-i18n.js")
        assert script.status_code == 200
        assert script.headers["content-type"].startswith("application/javascript")
        assert "__SKE_I18N__" in script.text
        assert "__skePortalDialog" in script.text
        assert "__skePortalEditorSummary" in script.text
        assert "ske-config-menu" in script.text
        assert 'class="nav-button cfg-trigger"' in script.text
        assert "const countChanges =" in script.text
        assert 'data-ske-theme="light"' in script.text
        assert 'data-ske-theme="green"' in script.text
        assert '"Schema Governance": "模式治理"' in script.text
        assert '"Add Class": "添加类"' in script.text
        assert '"Alignment Matrix": "对齐矩阵"' in script.text

        dialog_asset = app.state.portal_dialog_asset
        assert dialog_asset
        dialog_script = await client.get(f"/assets/{dialog_asset}")
        assert dialog_script.status_code == 200
        assert dialog_script.headers["content-type"].startswith("application/javascript")
        assert "window.confirm(" not in dialog_script.text
        assert 'const d=prompt("Enter new name:"' not in dialog_script.text
        assert '__skePortalDialog.prompt("Enter new name:"' in dialog_script.text
        assert '__skePortalDialog.form({title:"Add Property"' in dialog_script.text
        assert '__skePortalDialog.form({title:"Add Restriction"' in dialog_script.text
        assert '__skePortalDialog.form({title:"Add Axiom"' in dialog_script.text
        assert "disabled:c.length<2" not in dialog_script.text
        assert "H as SKEHandle" in dialog_script.text
        assert '"ske-node-actions"' in dialog_script.text
        assert "__skeOntologyClassAction" in dialog_script.text
        assert "SKE_editRestriction" in dialog_script.text
        assert "SKE_editAxiom" in dialog_script.text
        assert 'sourceHandle:"source",targetHandle:"target"' in dialog_script.text
        assert "__skePortalEditorSummary(u)" in dialog_script.text
        assert "__skePortalDialog.prompt" in dialog_script.text
        assert "__skePortalDialog.confirm" in dialog_script.text
        assert "__skePortalDialog.alert" in dialog_script.text

        handle_asset = app.state.portal_handle_asset
        assert handle_asset
        handle_script = await client.get(f"/assets/{handle_asset}")
        assert handle_script.status_code == 200
        assert handle_script.headers["content-type"].startswith("application/javascript")
        assert "Wt as H" in handle_script.text
        assert "react-flow__handle" in handle_script.text


@pytest.mark.asyncio
async def test_portal_refresh_switches_graph(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTICA_ALLOW_ANONYMOUS", "true")
    service = _service(tmp_path)
    first = service.create_graph(name="第一张图", kb_id="kb_portal_first", schema={})["graphId"]
    second = service.create_graph(name="第二张图", kb_id="kb_portal_second", schema={})["graphId"]
    service.build_from_records(first, entities=[{"name": "Alice", "type": "person"}])
    service.build_from_records(second, entities=[{"name": "Bob", "type": "person"}])

    app = create_portal_app(service=service, graph_id=first)
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://portal") as client:
        refreshed = await client.post("/api/portal/refresh", params={"graphId": second})
        assert refreshed.status_code == 200
        assert refreshed.json()["graphId"] == second

        assert (await client.get("/api/portal/info")).json()["name"] == "第二张图"

    nodes, _ = app.state.session.get_nodes(limit=100)
    assert [node["content"] for node in nodes] == ["Bob"]


@pytest.mark.asyncio
async def test_portal_defaults_to_available_graph(tmp_path, monkeypatch):
    monkeypatch.setenv("SEMANTICA_ALLOW_ANONYMOUS", "true")
    service = _service(tmp_path)
    graph_id_value = service.create_graph(
        name="默认图", kb_id="kb_portal_default", schema={}
    )["graphId"]

    app = create_portal_app(service=service)
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://portal") as client:
        assert (await client.get("/api/portal/info")).json()["graphId"] == graph_id_value


def test_portal_defaults_websocket_origins(tmp_path, monkeypatch):
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    monkeypatch.delenv("EXPLORER_CORS_ORIGINS", raising=False)
    monkeypatch.setenv("GRAPH_ENGINE_PORTAL_PORT", "19011")
    monkeypatch.setenv("SEMANTICA_ALLOW_ANONYMOUS", "true")

    app = create_portal_app(service=_service(tmp_path), graph_id="")
    origins = app.state.explorer_settings["allowed_origins"]

    assert "http://127.0.0.1:19011" in origins
    assert "http://localhost:19011" in origins
    assert "http://127.0.0.1:18010" in origins
    assert "http://127.0.0.1:18180" in origins
    assert "ALLOWED_ORIGINS" not in os.environ


def test_portal_blank_origin_env_uses_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "")
    monkeypatch.delenv("EXPLORER_CORS_ORIGINS", raising=False)
    monkeypatch.setenv("SEMANTICA_ALLOW_ANONYMOUS", "true")

    app = create_portal_app(service=_service(tmp_path), graph_id="")
    origins = app.state.explorer_settings["allowed_origins"]

    assert "http://127.0.0.1:18010" in origins
    assert "http://127.0.0.1:18180" in origins
    assert "http://localhost:18180" in origins
    assert os.environ["ALLOWED_ORIGINS"] == ""


def test_portal_respects_explicit_origin_allowlist(tmp_path, monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://portal.example:8443")
    monkeypatch.setenv("SEMANTICA_ALLOW_ANONYMOUS", "true")

    app = create_portal_app(service=_service(tmp_path), graph_id="")

    assert app.state.explorer_settings["allowed_origins"] == ["http://portal.example:8443"]
