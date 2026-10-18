"""Portal 面：把引擎图谱投影为 Semantica Knowledge Explorer 可读的 ContextGraph。

Explorer 前端与 REST API 由 ``semantica[explorer]`` 提供；本模块只负责：
1. 选定一张引擎图谱（``GRAPH_ENGINE_PORTAL_GRAPH_ID``，缺省为最新创建的图谱）；
2. 把实体/关系记录转换为 Explorer 的节点/边模型；
3. 提供显式刷新/切换图谱的 ``/api/portal/*`` 辅助端点。

Explorer 是只读门户：其内存内的编辑不会回写引擎存储，刷新后重新从引擎快照。
"""

from __future__ import annotations

import contextlib
import os
import re
import sys
import types
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from fastapi.routing import APIRoute


_PINECONE_COMPAT_INSTALLED = False
_I18N_ROUTE = "/portal-i18n.js"
_DIALOG_GLOBAL = "window.__skePortalDialog"
_STYLE_IMPORT = re.compile(r'import\{([^}]+)\}from"(\./style-[^"]+\.js)";')


def _install_pinecone_import_compat() -> None:
    """绕过已知的 ``pinecone-client`` 改名桩，仅供 Explorer 导入 ContextGraph。

    ``semantica.context`` 的包级导入会加载 vector_store，而当前环境里的
    ``pinecone`` 是只抛改名提示的桩包；Explorer 实际不访问 Pinecone。这里提供
    一个最小占位模块，让未使用的可选依赖不阻断门户启动。
    """
    global _PINECONE_COMPAT_INSTALLED
    if _PINECONE_COMPAT_INSTALLED:
        return
    _PINECONE_COMPAT_INSTALLED = True
    try:
        import pinecone  # noqa: F401
    except Exception:
        module = types.ModuleType("pinecone")

        class _UnavailablePinecone:
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                raise RuntimeError("Pinecone is not installed; Explorer does not use it")

        class _UnavailableSpec(_UnavailablePinecone):
            pass

        module.Pinecone = _UnavailablePinecone
        module.ServerlessSpec = _UnavailableSpec
        module.PodSpec = _UnavailableSpec
        sys.modules["pinecone"] = module


def _load_explorer() -> tuple[Any, Any, Any]:
    _install_pinecone_import_compat()
    try:
        from semantica.context.context_graph import ContextGraph
        from semantica.explorer.app import create_app as create_explorer_app
        from semantica.explorer.session import GraphSession
    except Exception as exc:  # pragma: no cover - 依赖缺失时给出明确启动错误
        raise RuntimeError(
            "Semantica Explorer 不可用；请安装 semantica[explorer] 且保留包内 static 前端产物"
        ) from exc
    return ContextGraph, GraphSession, create_explorer_app


def _select_graph(service: Any, graph_id_value: str) -> dict[str, Any] | None:
    if graph_id_value:
        return service.get_graph(graph_id_value)
    items = service.list_graphs().get("items") or []
    return items[0] if items else None


def _node_payload(record: Any) -> dict[str, Any]:
    properties = dict(record.properties or {})
    properties.setdefault("name", record.name)
    properties.setdefault("normalizedName", record.normalized_name)
    properties.setdefault("aliases", list(record.aliases))
    properties.setdefault("evidence", [dict(item) for item in record.evidence])
    properties.setdefault("confidence", float(record.confidence))
    properties.setdefault("status", record.status)
    properties.setdefault("docId", record.doc_id)
    properties.setdefault("createdAt", record.created_at)
    properties.setdefault("updatedAt", record.updated_at)
    return {
        "id": record.entity_id,
        "type": record.entity_type,
        "content": record.name,
        "properties": properties,
    }


def _edge_payload(record: Any) -> dict[str, Any]:
    properties = dict(record.properties or {})
    properties.setdefault("evidence", [dict(item) for item in record.evidence])
    properties.setdefault("confidence", float(record.confidence))
    properties.setdefault("status", record.status)
    properties.setdefault("docId", record.doc_id)
    properties.setdefault("createdAt", record.created_at)
    properties.setdefault("updatedAt", record.updated_at)
    try:
        weight = float(properties.get("weight", record.confidence))
    except (TypeError, ValueError):
        weight = float(record.confidence)
    return {
        "id": record.relation_id,
        "source": record.source_entity_id,
        "target": record.target_entity_id,
        "type": record.relation_type,
        "weight": weight,
        "properties": properties,
    }


def build_explorer_session(service: Any, graph_id_value: str = "") -> tuple[Any, dict[str, Any]]:
    """Build an Explorer session from one engine graph snapshot."""
    ContextGraph, GraphSession, _ = _load_explorer()
    meta = _select_graph(service, graph_id_value)
    graph = ContextGraph(advanced_analytics=False)

    if meta is None:
        return GraphSession(graph), {
            "graphId": "",
            "name": "",
            "nodeCount": 0,
            "edgeCount": 0,
        }

    gid = str(meta.get("graphId") or "")
    if not gid:
        raise RuntimeError("Portal 选中的图谱缺少 graphId")

    entities = service.store.list_entities(gid)
    relations = service.store.list_relations(gid)
    graph.add_nodes([_node_payload(record) for record in entities])
    graph.add_edges([_edge_payload(record) for record in relations])
    return GraphSession(graph), {
        "graphId": gid,
        "name": str(meta.get("name") or ""),
        "nodeCount": len(entities),
        "edgeCount": len(relations),
    }


def _insert_before_spa(app: FastAPI, route: APIRoute) -> None:
    routes = app.router.routes
    for index, existing in enumerate(routes):
        if getattr(existing, "path", None) == "/{full_path:path}":
            routes.insert(index, route)
            return
    routes.append(route)


def _insert_before_asset_mount(app: FastAPI, route: APIRoute) -> None:
    routes = app.router.routes
    for index, existing in enumerate(routes):
        if getattr(existing, "path", None) == "/assets":
            routes.insert(index, route)
            return
    routes.append(route)


def _ontology_dialog_asset() -> Path | None:
    """定位承载本体编辑器对话框的 Explorer 动态资源。"""
    import semantica

    assets = Path(semantica.__file__).resolve().parent / "static" / "assets"
    for path in sorted(assets.glob("index-*.js")):
        source = path.read_text(encoding="utf-8", errors="replace")
        if 'prompt("Enter new name:"' in source and "OntologyWorkspace" in source:
            return path
    return None


def _ontology_handle_asset(index_asset: Path) -> Path | None:
    """定位动态资源中可导出 React Flow ``Handle`` 的共享样式模块。"""
    source = index_asset.read_text(encoding="utf-8", errors="replace")
    match = _STYLE_IMPORT.search(source)
    if not match:
        return None
    candidate = index_asset.with_name(Path(match.group(2)).name)
    if not candidate.is_file():
        return None
    module_source = candidate.read_text(encoding="utf-8", errors="replace")
    return candidate if "const Wt=T.memo(Ii(Hf))" in module_source else None


def _patch_handle_exports(source: str) -> str:
    """把 React Flow 内部 Handle 组件补导出，供本体画布节点复用。"""
    if "Wt as H" in source:
        return source
    marker = source.rfind("export{")
    if marker < 0:
        return source
    end = source.find("}", marker)
    if end < 0:
        return source
    return source[:end] + ",Wt as H" + source[end:]


def _patch_ontology_dialogs(source: str, handle_available: bool = False) -> str:
    """把 Explorer 的原生同步对话框调用桥接到门户自定义对话框。"""
    if _DIALOG_GLOBAL in source:
        return source

    def swap(old: str, new: str) -> None:
        nonlocal source
        source = source.replace(old, new, 1)

    if handle_available:
        match = _STYLE_IMPORT.search(source)
        if match:
            source = source[: match.end(1)] + ",H as SKEHandle" + source[match.end(1) :]
        swap(
            'kn={classNode:({data:c})=>t.jsxs("div",{style:wn,children:[t.jsx("div",{style:Cn,children:c.label}),t.jsx("div",{style:zn,children:c.type})]})}',
            'kn={classNode:({id:c,data:d})=>t.jsxs("div",{style:{...wn,position:"relative"},className:"ske-class-node",children:[t.jsx(SKEHandle,{id:"target",type:"target",position:"left",className:"ske-node-handle"}),t.jsx(SKEHandle,{id:"source",type:"source",position:"right",className:"ske-node-handle"}),t.jsx("div",{style:Cn,children:d.label}),t.jsx("div",{style:zn,children:d.type}),t.jsxs("div",{className:"ske-node-actions",children:[t.jsx("button",{type:"button",title:"Add Property",className:"nodrag nopan",onPointerDown:e=>e.stopPropagation(),onClick:e=>{e.stopPropagation(),window.__skeOntologyClassAction?.("property",c)},children:"→"}),t.jsx("button",{type:"button",title:"Add Restriction",className:"nodrag nopan",onPointerDown:e=>e.stopPropagation(),onClick:e=>{e.stopPropagation(),window.__skeOntologyClassAction?.("restriction",c)},children:"◇"}),t.jsx("button",{type:"button",title:"Add Axiom",className:"nodrag nopan",onPointerDown:e=>e.stopPropagation(),onClick:e=>{e.stopPropagation(),window.__skeOntologyClassAction?.("axiom",c)},children:"≡"})]})]})}',
        )
        swap(
            'w=i.useCallback(C=>n(d=>Lt({...C,markerEnd:{type:Pt.ArrowClosed}},d)),[n])',
            'w=i.useCallback(async C=>{const d=await window.__skePortalDialog.form({title:"Add Property",message:"Create an object property for the new connection.",fields:[{name:"label",label:"Property name",type:"text",value:"hasProperty",required:!0}],confirmLabel:"Add"});if(!d)return;const T=`prop_${Date.now()}`,m={...C,id:T,label:d.label||"hasProperty",type:"smoothstep",animated:!0,style:{stroke:"#4aa3ff",strokeWidth:2},markerEnd:{type:Pt.ArrowClosed,color:"#4aa3ff"}};n(E=>Lt(m,E));y(E=>({...E,added_properties:[...E.added_properties,T],modified_properties:{...E.modified_properties,[T]:{label:m.label,source:m.source,target:m.target}}}));window.__skePortalDialog.toast("Property added: "+m.label)},[n])',
        )

    swap(
        't.jsxs("button",{style:D,onClick:_,disabled:c.length<2,children:[t.jsx(Nt,{size:14}),"Add Property"]})',
        't.jsxs("button",{style:D,onClick:_,children:[t.jsx(Nt,{size:14}),"Add Property"]})',
    )
    swap(
        'v=i.useCallback(()=>{const C=`class_${Date.now()}`,d={id:C,type:"classNode",position:{x:Math.random()*400,y:Math.random()*300},data:{label:"NewClass",type:"owl:Class"}};e(T=>[...T,d]),y(T=>({...T,added_classes:[...T.added_classes,C]}))},[e])',
        'v=i.useCallback(()=>{const C=`class_${Date.now()}`,d={id:C,type:"classNode",position:{x:Math.random()*400,y:Math.random()*300},data:{label:"NewClass",type:"owl:Class"}};e(T=>[...T,d]),y(T=>({...T,added_classes:[...T.added_classes,C]}))},[e])',
    )
    swap(
        '_=i.useCallback(()=>{if(c.length<2){alert("Add at least two classes before creating a property edge.");return}const C=`prop_${Date.now()}`,d={id:C,source:c[0].id,target:c[1].id,label:"hasProperty",type:"smoothstep",animated:!0};n(T=>[...T,d]),y(T=>({...T,added_properties:[...T.added_properties,C]}))},[c,n])',
        '_=i.useCallback(async(R0)=>{if(c.length<2){window.__skePortalDialog.alert("Add at least two classes before creating a property edge.");return}const S0=R0?.id??c[0].id,T0=c.find(d=>d.id!==S0)?.id??c[0].id,C=await window.__skePortalDialog.form({title:"Add Property",message:"Create an object property between two classes.",fields:[{name:"label",label:"Property name",type:"text",value:"hasProperty",required:!0},{name:"source",label:"Source class",type:"select",options:c.map(d=>({value:d.id,label:String(d.data?.label??d.id)})),value:S0},{name:"target",label:"Target class",type:"select",options:c.map(d=>({value:d.id,label:String(d.data?.label??d.id)})),value:T0}],confirmLabel:"Add"});if(!C)return;const d={id:`prop_${Date.now()}`,source:C.source,target:C.target,sourceHandle:"source",targetHandle:"target",label:C.label||"hasProperty",type:"smoothstep",animated:!0,style:{stroke:"#4aa3ff",strokeWidth:2},markerEnd:{type:Pt.ArrowClosed,color:"#4aa3ff"}};n(T=>[...T,d]);y(T=>({...T,added_properties:[...T.added_properties,d.id],modified_properties:{...T.modified_properties,[d.id]:{label:d.label,source:d.source,target:d.target}}}));window.__skePortalDialog.toast("Property added: "+d.label)},[c,n])',
    )
    swap(
        'P=i.useCallback(()=>{y(C=>({...C,added_restrictions:[...C.added_restrictions,{type:"someValuesFrom",value:""}]}))},[])',
        'P=i.useCallback(async(R1)=>{if(c.length<1){window.__skePortalDialog.alert("Add at least one class before creating a restriction.");return}const C=await window.__skePortalDialog.form({title:"Add Restriction",message:"Attach an OWL restriction to a class.",fields:[{name:"classId",label:"Class",type:"select",options:c.map(d=>({value:d.id,label:String(d.data?.label??d.id)})),value:R1?.id??c[0].id},{name:"type",label:"Restriction type",type:"select",options:[{value:"someValuesFrom",label:"someValuesFrom"},{value:"allValuesFrom",label:"allValuesFrom"},{value:"hasValue",label:"hasValue"},{value:"minCardinality",label:"minCardinality"},{value:"maxCardinality",label:"maxCardinality"}],value:"someValuesFrom"},{name:"value",label:"Value / target",type:"text",value:"",required:!0}],confirmLabel:"Add"});if(!C)return;const K=c.find(d=>d.id===C.classId);const d={classId:C.classId,className:String(K?.data?.label??C.classId),type:C.type,value:C.value};y(T=>({...T,added_restrictions:[...T.added_restrictions,d]}));window.__skePortalDialog.toast("Restriction added: "+d.type+" "+d.value)},[c])',
    )
    swap(
        'W=i.useCallback(()=>{y(C=>({...C,added_axioms:[...C.added_axioms,{type:"subClassOf",value:""}]}))},[])',
        'W=i.useCallback(async(R2)=>{if(c.length<1){window.__skePortalDialog.alert("Add at least one class before creating an axiom.");return}const C=await window.__skePortalDialog.form({title:"Add Axiom",message:"Record an ontology axiom in the draft.",fields:[{name:"type",label:"Axiom type",type:"select",options:[{value:"subClassOf",label:"subClassOf"},{value:"equivalentClass",label:"equivalentClass"},{value:"disjointWith",label:"disjointWith"},{value:"domain",label:"domain"},{value:"range",label:"range"}],value:"subClassOf"},{name:"subject",label:"Subject",type:"select",options:c.map(d=>({value:d.id,label:String(d.data?.label??d.id)})),value:R2?.id??c[0].id},{name:"object",label:"Object",type:"text",value:"",required:!0}],confirmLabel:"Add"});if(!C)return;const K=c.find(d=>d.id===C.subject);const d={type:C.type,subject:C.subject,subjectLabel:String(K?.data?.label??C.subject),object:C.object};y(T=>({...T,added_axioms:[...T.added_axioms,d]}));window.__skePortalDialog.toast("Axiom added: "+d.type+" "+d.object)},[c])',
    )
    swap(
        't.jsx("div",{style:{flex:1}}),t.jsxs("button",{style:D,onClick:L,disabled:x,children:[t.jsx(xt,{size:14}),x?"Saving...":"Propose"]})',
        't.jsx("span",{id:"ske-editor-summary","data-ske-i18n-ui":"1",style:{marginLeft:"auto",display:"inline-flex",alignItems:"center",padding:"0 10px",color:"#8fa8c6",fontSize:"12px",whiteSpace:"nowrap"},children:window.__skePortalEditorSummary(u)}),t.jsxs("button",{style:D,onClick:L,disabled:x,children:[t.jsx(xt,{size:14}),x?"Saving...":"Propose"]})',
    )
    swap(
        'b&&t.jsxs("div",{style:{...U,left:b.x,top:b.y},children:[t.jsxs("div",{style:H,onClick:z,children:[t.jsx(ts,{size:14}),"Rename"]}),t.jsxs("div",{style:H,onClick:R,children:[t.jsx(Oe,{size:14}),"Delete"]})]})',
        'b&&t.jsxs("div",{style:{...U,left:b.x,top:b.y},children:[b.type==="node"&&t.jsxs(t.Fragment,{children:[t.jsxs("div",{style:H,onClick:()=>{_(b.element),k(null)},children:[t.jsx(Nt,{size:14}),"Add Property"]}),t.jsxs("div",{style:H,onClick:()=>{P(b.element),k(null)},children:[t.jsx(Ue,{size:14}),"Add Restriction"]}),t.jsxs("div",{style:H,onClick:()=>{W(b.element),k(null)},children:[t.jsx(ft,{size:14}),"Add Axiom"]})]}),t.jsxs("div",{style:H,onClick:z,children:[t.jsx(ts,{size:14}),"Rename"]}),t.jsxs("div",{style:H,onClick:R,children:[t.jsx(Oe,{size:14}),"Delete"]})]})',
    )

    swap(
        "z=i.useCallback(()=>{const C=b?.element??o;",
        "z=i.useCallback(async()=>{const C=b?.element??o;",
    )
    swap(
        'I=i.useCallback(()=>{const C=c.map((d,T)=>({...d,position:{x:T%4*200,y:Math.floor(T/4)*150}}));e(C)},[c,e])',
        'SKE_editRestriction=async C=>{const d=u.added_restrictions[C];if(!d)return;const T=await window.__skePortalDialog.form({title:"Edit Restriction",message:"Update this OWL restriction.",fields:[{name:"classId",label:"Class",type:"select",options:c.map(K=>({value:K.id,label:String(K.data?.label??K.id)})),value:d.classId},{name:"type",label:"Restriction type",type:"select",options:[{value:"someValuesFrom",label:"someValuesFrom"},{value:"allValuesFrom",label:"allValuesFrom"},{value:"hasValue",label:"hasValue"},{value:"minCardinality",label:"minCardinality"},{value:"maxCardinality",label:"maxCardinality"}],value:d.type},{name:"value",label:"Value / target",type:"text",value:d.value,required:!0}],confirmLabel:"Save"});if(!T)return;const m=c.find(K=>K.id===T.classId);y(K=>{const Q=[...K.added_restrictions];Q[C]={classId:T.classId,className:String(m?.data?.label??T.classId),type:T.type,value:T.value};return{...K,added_restrictions:Q}})},SKE_removeRestriction=async C=>{const d=u.added_restrictions[C];if(!d||!(await window.__skePortalDialog.confirm("Remove this restriction?")))return;y(T=>({...T,added_restrictions:T.added_restrictions.filter((m,K)=>K!==C),removed_restrictions:[...T.removed_restrictions,d]}))},SKE_editAxiom=async C=>{const d=u.added_axioms[C];if(!d)return;const T=await window.__skePortalDialog.form({title:"Edit Axiom",message:"Update this ontology axiom.",fields:[{name:"type",label:"Axiom type",type:"select",options:[{value:"subClassOf",label:"subClassOf"},{value:"equivalentClass",label:"equivalentClass"},{value:"disjointWith",label:"disjointWith"},{value:"domain",label:"domain"},{value:"range",label:"range"}],value:d.type},{name:"subject",label:"Subject",type:"select",options:c.map(K=>({value:K.id,label:String(K.data?.label??K.id)})),value:d.subject},{name:"object",label:"Object",type:"text",value:d.object,required:!0}],confirmLabel:"Save"});if(!T)return;const m=c.find(K=>K.id===T.subject);y(K=>{const Q=[...K.added_axioms];Q[C]={type:T.type,subject:T.subject,subjectLabel:String(m?.data?.label??T.subject),object:T.object};return{...K,added_axioms:Q}})},SKE_removeAxiom=async C=>{const d=u.added_axioms[C];if(!d||!(await window.__skePortalDialog.confirm("Remove this axiom?")))return;y(T=>({...T,added_axioms:T.added_axioms.filter((m,K)=>K!==C),removed_axioms:[...T.removed_axioms,d]}))},I=i.useCallback(()=>{const C=c.map((d,T)=>({...d,position:{x:T%4*200,y:Math.floor(T/4)*150}}));e(C)},[c,e])',
    )
    swap(
        'J={position:"absolute",right:0,top:0,bottom:0,width:"320px",background:"rgba(9, 19, 34, 0.95)",borderLeft:"1px solid rgba(140, 192, 255, 0.12)",padding:"20px",overflow:"auto",backdropFilter:"blur(18px)"};return',
        'J={position:"absolute",right:0,top:0,bottom:0,width:"320px",background:"rgba(9, 19, 34, 0.95)",borderLeft:"1px solid rgba(140, 192, 255, 0.12)",padding:"20px",overflow:"auto",backdropFilter:"blur(18px)"};const SKE_ITEM_STYLE={display:"flex",alignItems:"center",gap:"6px",padding:"7px 8px",borderRadius:"7px",border:"1px solid rgba(127,208,255,0.12)",background:"rgba(74,163,255,0.06)",marginBottom:"6px",fontSize:"12px"},SKE_MINI_BUTTON={padding:"2px 7px",borderRadius:"5px",border:"1px solid rgba(127,208,255,0.2)",background:"transparent",color:"#7fd0ff",fontSize:"11px",cursor:"pointer"},SKE_SECTION_LABEL={display:"block",color:"#8fa8c6",fontSize:"12px",marginBottom:"6px",fontWeight:600};return',
    )
    swap(
        't.jsx("div",{style:{color:"#ebf3ff",fontSize:"13px",wordBreak:"break-all"},children:o.id})]}),!("source"in o)&&t.jsxs(t.Fragment,{children:[',
        't.jsx("div",{style:{color:"#ebf3ff",fontSize:"13px",wordBreak:"break-all"},children:o.id})]}),"source"in o&&t.jsxs("div",{style:{marginBottom:"12px"},children:[t.jsx("label",{style:{display:"block",color:"#8fa8c6",fontSize:"12px",marginBottom:"4px"},children:"Property name"}),t.jsx("input",{type:"text",value:String(l.find(C=>C.id===o.id)?.label??o.label??""),onChange:C=>{const d=C.target.value;n(T=>T.map(m=>m.id===o.id?{...m,label:d}:m));y(T=>({...T,modified_properties:{...T.modified_properties,[o.id]:{...(T.modified_properties[o.id]||{}),label:d,source:o.source,target:o.target}}}))},style:{width:"100%",padding:"8px",borderRadius:"6px",border:"1px solid rgba(127, 208, 255, 0.2)",background:"rgba(3, 9, 18, 0.8)",color:"#ebf3ff",fontSize:"13px"}})]}),!("source"in o)&&t.jsxs(t.Fragment,{children:[',
    )
    swap(
        't.jsxs("div",{style:{marginBottom:"12px"},children:[t.jsx("label",{style:{display:"block",color:"#8fa8c6",fontSize:"12px",marginBottom:"4px"},children:"Type"}),t.jsx("div",{style:{color:"#ebf3ff",fontSize:"13px"},children:o.data.type||"owl:Class"})]})]})',
        't.jsxs("div",{style:{marginBottom:"12px"},children:[t.jsx("label",{style:{display:"block",color:"#8fa8c6",fontSize:"12px",marginBottom:"4px"},children:"Type"}),t.jsx("div",{style:{color:"#ebf3ff",fontSize:"13px"},children:o.data.type||"owl:Class"})]}),t.jsxs("div",{style:{marginTop:"16px"},children:[t.jsx("div",{style:SKE_SECTION_LABEL,children:"Restrictions"}),u.added_restrictions.map((C,d)=>C.classId===o.id?t.jsxs("div",{style:SKE_ITEM_STYLE,children:[t.jsx("span",{style:{flex:1,minWidth:0,overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap"},children:C.type+" "+C.value}),t.jsx("button",{type:"button",style:SKE_MINI_BUTTON,onClick:()=>SKE_editRestriction(d),children:"Edit"}),t.jsx("button",{type:"button",style:SKE_MINI_BUTTON,onClick:()=>SKE_removeRestriction(d),children:"Delete"})]},d):null)]}),t.jsxs("div",{style:{marginTop:"16px"},children:[t.jsx("div",{style:SKE_SECTION_LABEL,children:"Axioms"}),u.added_axioms.map((C,d)=>C.subject===o.id?t.jsxs("div",{style:SKE_ITEM_STYLE,children:[t.jsx("span",{style:{flex:1,minWidth:0,overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap"},children:C.type+" "+C.object}),t.jsx("button",{type:"button",style:SKE_MINI_BUTTON,onClick:()=>SKE_editAxiom(d),children:"Edit"}),t.jsx("button",{type:"button",style:SKE_MINI_BUTTON,onClick:()=>SKE_removeAxiom(d),children:"Delete"})]},d):null)]})]})',
    )
    swap(
        'const d=prompt("Enter new name:",String(C.data.label??""));',
        f'const d=await {_DIALOG_GLOBAL}.prompt("Enter new name:",String(C.data.label??""));',
    )
    swap(
        'i.useEffect(()=>{const C=()=>k(null);return window.addEventListener("click",C),()=>window.removeEventListener("click",C)},[])',
        'i.useEffect(()=>{const C=()=>k(null);return window.addEventListener("click",C),()=>window.removeEventListener("click",C)},[]),i.useEffect(()=>{window.__skeOntologyClassAction=(C,d)=>{const T=c.find(m=>m.id===d);if(!T)return;if(C==="property")_(T);else if(C==="restriction")P(T);else if(C==="axiom")W(T)};return()=>{delete window.__skeOntologyClassAction}},[c,_,P,W])',
    )
    swap("window.confirm(", f"await {_DIALOG_GLOBAL}.confirm(")
    source = re.sub(
        r"(?<![\w.$])alert\(", f"{_DIALOG_GLOBAL}.alert(", source
    )
    return source


def _inject_i18n_script(html: str) -> str:
    """在 Explorer 首屏前注入运行时语言包与门户 UI。"""
    if _I18N_ROUTE in html:
        return html
    tag = f'<script src="{_I18N_ROUTE}"></script>'
    marker = html.rfind("</head>")
    if marker < 0:
        marker = html.rfind("</body>")
    if marker < 0:
        return tag + html
    return html[:marker] + tag + html[marker:]


def _explorer_index_response() -> HTMLResponse:
    import semantica

    index_path = Path(semantica.__file__).resolve().parent / "static" / "index.html"
    if not index_path.is_file():
        return HTMLResponse("<h2>Explorer UI not available</h2>", status_code=200)
    return HTMLResponse(
        _inject_i18n_script(index_path.read_text(encoding="utf-8")),
        headers={"Cache-Control": "no-cache"},
    )


def _replace_get_route(app: FastAPI, path: str, endpoint: Any) -> None:
    route = APIRoute(path, endpoint, methods=["GET"], include_in_schema=False)
    for index, existing in enumerate(app.router.routes):
        if getattr(existing, "path", None) == path and "GET" in getattr(
            existing, "methods", set()
        ):
            app.router.routes[index] = route
            return
    app.router.routes.insert(0, route)


def _default_allowed_origins(portal_port: int) -> str:
    """Explorer 的 WebSocket 握手按 Origin 精确匹配，必须显式列出门户入口。"""
    ports = sorted({portal_port, 18010, 18011, 18180})
    origins: list[str] = []
    for port in ports:
        origins.extend(
            (
                f"http://localhost:{port}",
                f"http://127.0.0.1:{port}",
                f"http://[::1]:{port}",
            )
        )
    return ",".join(origins)


@contextlib.contextmanager
def _explorer_origin_defaults(portal_port: int):
    """只在构造 Explorer 应用时注入默认 Origin，不污染进程环境。"""
    explicit = bool(
        (os.environ.get("ALLOWED_ORIGINS") or "").strip()
        or (os.environ.get("EXPLORER_CORS_ORIGINS") or "").strip()
    )
    if explicit:
        yield
        return
    previous = os.environ.get("ALLOWED_ORIGINS")
    os.environ["ALLOWED_ORIGINS"] = _default_allowed_origins(portal_port)
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("ALLOWED_ORIGINS", None)
        else:
            os.environ["ALLOWED_ORIGINS"] = previous


def create_portal_app(service: Any | None = None, graph_id: str | None = None) -> FastAPI:
    """Create the Explorer portal app over a snapshot of an engine graph."""
    from ..config import Settings
    from ..runtime import get_service

    settings = Settings()
    svc = service or get_service()
    requested_graph = settings.portal_graph_id if graph_id is None else graph_id
    session, current = build_explorer_session(svc, requested_graph)

    if not os.environ.get("SEMANTICA_API_KEY") and not os.environ.get("SEMANTICA_ALLOW_ANONYMOUS"):
        os.environ["SEMANTICA_ALLOW_ANONYMOUS"] = "true"

    _, _, create_explorer_app = _load_explorer()
    with _explorer_origin_defaults(settings.portal_port):
        app = create_explorer_app(session=session)
    app.state.portal_service = svc
    app.state.portal_info = current
    dialog_asset = _ontology_dialog_asset()
    app.state.portal_dialog_asset = dialog_asset.name if dialog_asset else ""
    handle_asset = _ontology_handle_asset(dialog_asset) if dialog_asset else None
    app.state.portal_handle_asset = handle_asset.name if handle_asset else ""

    async def portal_i18n_script() -> Response:
        return Response(
            content=Path(__file__).with_name("portal_i18n.js").read_bytes(),
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache"},
        )

    async def portal_dialog_script() -> Response:
        assert dialog_asset is not None
        return Response(
            content=_patch_ontology_dialogs(
                dialog_asset.read_text(encoding="utf-8", errors="replace"),
                handle_available=handle_asset is not None,
            ),
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache"},
        )

    async def portal_handle_script() -> Response:
        assert handle_asset is not None
        return Response(
            content=_patch_handle_exports(
                handle_asset.read_text(encoding="utf-8", errors="replace")
            ),
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache"},
        )

    async def portal_index() -> HTMLResponse:
        return _explorer_index_response()

    async def portal_spa(full_path: str) -> HTMLResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        return _explorer_index_response()

    _replace_get_route(app, "/", portal_index)
    _replace_get_route(app, "/{full_path:path}", portal_spa)

    async def portal_info() -> dict[str, Any]:
        graphs = svc.list_graphs().get("items") or []
        return {
            **app.state.portal_info,
            "availableGraphs": [
                {"graphId": item.get("graphId"), "name": item.get("name")}
                for item in graphs
            ],
        }

    async def portal_refresh(graphId: str = Query(default="")) -> dict[str, Any]:
        requested = graphId.strip() or str(app.state.portal_info.get("graphId") or "")
        refreshed_session, refreshed = build_explorer_session(svc, requested)
        app.state.session = refreshed_session
        app.state.portal_info = refreshed
        return refreshed

    _insert_before_spa(
        app, APIRoute("/api/portal/info", portal_info, methods=["GET"], tags=["Portal"])
    )
    _insert_before_spa(
        app,
        APIRoute(_I18N_ROUTE, portal_i18n_script, methods=["GET"], tags=["Portal"]),
    )
    if dialog_asset is not None:
        _insert_before_asset_mount(
            app,
            APIRoute(
                f"/assets/{dialog_asset.name}",
                portal_dialog_script,
                methods=["GET"],
                include_in_schema=False,
            ),
        )
    if handle_asset is not None:
        _insert_before_asset_mount(
            app,
            APIRoute(
                f"/assets/{handle_asset.name}",
                portal_handle_script,
                methods=["GET"],
                include_in_schema=False,
            ),
        )
    _insert_before_spa(
        app,
        APIRoute("/api/portal/refresh", portal_refresh, methods=["POST"], tags=["Portal"]),
    )
    return app
