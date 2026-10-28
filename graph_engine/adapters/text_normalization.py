"""将富文本正文变成抽取用可读文本，不改文档原件或解释业务内容。

Markdown 代码先作为不透明片段保护；仅在代码外发现明确 HTML 结构时转换。
本模块只解析字符串，不加载图片、链接或其他外部资源。
"""

from __future__ import annotations

import re
from html.parser import HTMLParser


_BLOCK_TAGS = {
    "html", "body", "article", "section", "div", "p", "blockquote", "pre",
    "ul", "ol", "li", "dl", "dt", "dd", "header", "footer", "main",
    "h1", "h2", "h3", "h4", "h5", "h6", "table", "thead", "tbody", "tfoot",
    "tr", "caption", "figure", "figcaption",
}
_INLINE_TAGS = {"span", "b", "strong", "i", "em", "u", "s", "small", "sub", "sup", "a", "font", "code"}
_CELL_TAGS = {"td", "th"}
_VOID_TAGS = {"br", "hr", "img", "wbr", "input", "meta", "link"}
_HIDDEN_TAGS = {"script", "style"}
_KNOWN_TAGS = _BLOCK_TAGS | _INLINE_TAGS | _CELL_TAGS | _VOID_TAGS | _HIDDEN_TAGS
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)([\s\S]*?)(?<!`)\1(?!`)")


def _protect_code(text: str) -> tuple[str, dict[str, str]]:
    prefix = "\ue000code"
    while prefix in text:
        prefix += "_"
    protected: dict[str, str] = {}

    def keep(value: str) -> str:
        key = f"{prefix}{len(protected)}\ue001"
        protected[key] = value
        return key

    parts: list[str] = []
    fenced: list[str] = []
    marker = ""
    for line in text.splitlines(keepends=True):
        if marker:
            fenced.append(line)
            if re.fullmatch(r" {0,3}" + re.escape(marker[0]) + "{" + str(len(marker)) + r",}[ \t]*(?:\r?\n)?", line):
                parts.append(keep("".join(fenced)))
                marker, fenced = "", []
            continue
        match = _FENCE.match(line)
        if match:
            marker = match.group(1)
            fenced = [line]
        else:
            parts.append(line)
    if fenced:
        parts.append(keep("".join(fenced)))
    masked = "".join(parts)
    masked = _INLINE_CODE.sub(lambda match: keep(match.group(0)), masked)
    return masked, protected


class _ReadableHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.open_inline: set[str] = set()
        self.hidden: list[str] = []
        self.rich = False

    def _break(self, paragraph: bool = False) -> None:
        separator = "\n\n" if paragraph else "\n"
        if self.parts and self.parts[-1] in {"\n", "\n\n"}:
            if len(separator) > len(self.parts[-1]):
                self.parts[-1] = separator
        else:
            self.parts.append(separator)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _INLINE_TAGS and attrs and not any(value is not None for _, value in attrs):
            # HTMLParser also accepts "a<b 且 c>d" as a <b> start tag with
            # boolean attributes. Preserve such comparison text, even in a
            # document that contains real rich-text blocks elsewhere.
            if not self.hidden:
                self.parts.append(self.get_starttag_text())
            return
        if tag in _KNOWN_TAGS:
            # A bare unmatched inline token may be a prose example, such as
            # "使用 <span> 标签". A pair, attributes, or block is stronger evidence.
            if tag not in _INLINE_TAGS or any(value is not None for _, value in attrs):
                self.rich = True
            else:
                self.open_inline.add(tag)
        if self.hidden:
            if tag in _HIDDEN_TAGS:
                self.hidden.append(tag)
            return
        if tag in _HIDDEN_TAGS:
            self.hidden.append(tag)
        elif tag in _BLOCK_TAGS:
            self._break(tag in {"p", "div", "section", "article"})
        elif tag in {"br", "hr"}:
            self._break()
        elif tag in _CELL_TAGS:
            self.parts.append("\t")
        elif tag not in _KNOWN_TAGS:
            self.parts.append(self.get_starttag_text())

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in _VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.open_inline:
            self.rich = True
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag in _BLOCK_TAGS:
            self._break(tag in {"p", "div", "section", "article"})
        elif tag in _CELL_TAGS:
            self.parts.append("\t")
        elif tag not in _KNOWN_TAGS:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            # Whitespace-only HTML indentation does not introduce table rows.
            if data.strip() or "\n" not in data:
                self.parts.append(data)


def normalize_extraction_text(text: str) -> str:
    """保守转换明确 HTML 富文本；普通正文与 Markdown 原样返回。

    输出坐标属于抽取正文；不生成指向原文的 offset 或持久化原文映射。
    """
    if not text or "<" not in text:
        return text
    masked, protected = _protect_code(text)
    parser = _ReadableHTML()
    parser.feed(masked)
    parser.close()
    if not parser.rich:
        return text
    readable = "".join(parser.parts).replace("\xa0", " ")
    readable = re.sub(r"[ \r\f\v]+", " ", readable)
    readable = re.sub(r"\t[ \t]+", "\t", readable)
    readable = re.sub(r"[ \t]*\n[ \t]*", "\n", readable)
    readable = re.sub(r"\n{3,}", "\n\n", readable).strip()
    for key, value in protected.items():
        readable = readable.replace(key, value)
    return readable


__all__ = ["normalize_extraction_text"]
