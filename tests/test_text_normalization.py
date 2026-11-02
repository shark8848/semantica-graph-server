"""富文本 TXT 抽取正文规范化；全部离线执行。"""

from __future__ import annotations

import pytest

from graph_engine.adapters import candidate_terms
from graph_engine.adapters.text_normalization import normalize_extraction_text
from graph_engine.application.service import GraphEngineService
from graph_engine.persistence.sqlite_store import SqliteGraphStore


@pytest.mark.parametrize("text", [
    "普通文本：50元套餐，速度 < 100，余额 > 0。\n第二行。",
    "使用 <span> 标签。A &amp; B 保留原样。",
    "# Markdown\n**套餐** 与 `field_name`，a<b 且 c>d。",
    "```html\n<table><tr><td>这是标签样例</td></tr></table>\n```\n正文",
    "~~~html\n<span style='color:red'>样例</span>\n~~~\n正文",
    "行内 `<span>代码样例</span>` 和 ``<table>样例</table>``。",
    "```html\n<div>未闭合的代码围栏",
    "邮件 <user@example.com> 和 <https://example.test/path>。",
])
def test_plain_text_markdown_and_code_examples_are_unchanged(text):
    assert normalize_extraction_text(text) == text


def test_table_preserves_cells_rows_paragraphs_and_decodes_entities():
    raw = (
        '<p>套餐&nbsp;&amp;&nbsp;活动</p><table><tr><th>名称</th><th>价格</th></tr>'
        '<tr>\n<td>畅享套餐</td>\n<td><span style="color:red">50元</span></td></tr></table>'
        '<p>业务条件&#xff1a;余额 &gt; 0</p>'
    )
    actual = normalize_extraction_text(raw)
    assert actual == "套餐 & 活动\n\n名称\t价格\n畅享套餐\t50元\n\n业务条件：余额 > 0"
    assert "<" not in actual and "&nbsp;" not in actual


def test_inline_markup_does_not_split_a_word_or_drop_readable_text():
    raw = '「50<span style="color:red">元</span>套餐」包含「流量包」。'
    assert normalize_extraction_text(raw) == '「50元套餐」包含「流量包」。'
    assert [item["name"] for item in candidate_terms(normalize_extraction_text(raw))] == ["50元套餐", "流量包"]


def test_comparison_symbols_are_preserved_inside_rich_text_too():
    assert normalize_extraction_text('<p>a<b 且 c>d，余额 < 100 且速度 > 0。</p>') == 'a<b 且 c>d，余额 < 100 且速度 > 0。'


def test_scripts_styles_attributes_and_image_urls_never_become_body_text():
    raw = (
        '<div>可读正文<script>window.bad = "不要抽取";</script>'
        '<style>.hidden { content: "样式内容"; }</style>'
        '<img src="https://example.invalid/image" alt="图片属性">'
        '<a href="https://example.invalid/attachment">附件说明</a></div>'
    )
    assert normalize_extraction_text(raw) == "可读正文附件说明"


@pytest.mark.parametrize(("raw", "expected"), [
    ('<div>未闭合<p>第二段<span style="color:red">50元', "未闭合\n\n第二段50元"),
    ('<table><tr><td>单元格一<td>单元格二', "单元格一\t单元格二"),
    ('<p>正文</p><script>未闭合脚本', "正文"),
    ('<SPAN>「活动」</SPAN>与「套餐」。', "「活动」与「套餐」。"),
])
def test_incomplete_and_case_insensitive_html_is_stable(raw, expected):
    assert normalize_extraction_text(raw) == expected


def test_rich_text_and_markdown_code_can_coexist_without_cleaning_code():
    code = '```html\n<span style="color:red">样例&nbsp;</span>\n```\n'
    raw = '<p>可读&nbsp;正文</p>\n' + code + '\n行内 `<b>示例</b>` 和 <span>真实内容</span>。'
    actual = normalize_extraction_text(raw)
    assert "可读 正文" in actual and "和 真实内容。" in actual
    assert code in actual and '`<b>示例</b>`' in actual


def test_text_build_uses_the_same_readable_body_for_candidates_llm_and_relation_evidence(tmp_path, monkeypatch):
    from graph_engine.application import service as service_module
    raw = '<div>「50<span style="color:red">元套餐</span>」包含「流量包」。</div>'
    readable = '「50元套餐」包含「流量包」。'
    seen = []
    original_candidates = service_module.adapters.candidate_terms
    original_relations = service_module.adapters.extract_text_relations

    def candidates(text):
        seen.append(("candidates", text))
        return original_candidates(text)

    def enhance(text, entities, *, model="", allowed_types=None):
        seen.append(("llm", text))
        return entities, {"enabled": True, "test": True}

    def relations(text, entities, **kwargs):
        seen.append(("relations", text))
        # This test exercises actual rule extraction without importing an LLM.
        kwargs["llm"] = False
        return original_relations(text, entities, **kwargs)

    monkeypatch.setattr(service_module.adapters, "candidate_terms", candidates)
    monkeypatch.setattr(service_module.adapters, "enhance_text_entities", enhance)
    monkeypatch.setattr(service_module.adapters, "extract_text_relations", relations)
    monkeypatch.setattr(service_module.core_writeback, "write_assets", lambda *args, **kwargs: None)
    svc = GraphEngineService(SqliteGraphStore(str(tmp_path / "graph.db")))
    gid = svc.create_graph(name="测试图", kb_id="kb-html", schema={})["graphId"]
    result = svc.build_from_text(gid, text=raw, doc_id="doc-source", title="套餐文档", llm=True)
    assert seen == [("candidates", readable), ("llm", readable), ("relations", readable)]
    assert {item["name"] for item in result["entities"]} == {"套餐文档", "50元套餐", "流量包"}
    assert result["relationCount"] == 1
    evidence = result["relations"][0]["evidence"]
    assert evidence == [{"docId": "doc-source", "snippet": "「50元套餐」包含「流量包」"}]
    assert all(item["docId"] == "doc-source" for item in result["entities"])
