#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""export_word.py —— 从面试准备主单页导出「资料全文」与「考前小抄」两份 Word 便携版。

为什么单独出 Word：
  HTML 单页适合屏幕交互（搜索/折叠/跳转），但面试当天不方便翻；随身带两份 .docx，
  一份速扫（考前小抄）、一份查细节（资料全文），手机/平板/打印都能看。

用法：
  python scripts/export_word.py --html 面试准备-{岗位}-{日期}.html
  python scripts/export_word.py --html ... --out-dir <输出目录>

输出（默认与 HTML 同目录）：
  资料全文-{岗位}-{日期}.docx
  考前小抄-{岗位}-{日期}.docx

只用 Python 3 标准库（zipfile + html.parser + xml 字符串），无需安装任何第三方包，
适用于 WorkBuddy / Codex CLI / Gemini CLI / DeepSeek Harness 等所有支持 Skill 的 Agent。
"""
import argparse
import html
import os
import re
import sys
import zipfile
from html.parser import HTMLParser
from xml.sax.saxutils import escape as xml_escape

VOID = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "source", "wbr"}
SKIP_TAGS = {"script", "style", "button", "input", "select", "textarea", "noscript"}
BLOCK_TAGS = {
    "p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "ul", "ol",
    "blockquote", "pre", "table", "tr", "hr", "summary", "details",
    "section", "article", "header", "footer", "figure", "figcaption",
}
HEADING_LEVEL = {"h1": 1, "h2": 2, "h3": 3, "h4": 3, "h5": 4, "h6": 4}


class Node:
    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []


class Text:
    def __init__(self, value):
        self.value = value


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        n = Node(tag, attrs)
        self.stack[-1].children.append(n)
        if tag not in VOID:
            self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag.lower(), attrs))

    def handle_endtag(self, tag):
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(Text(data))


def parse(fragment):
    b = TreeBuilder()
    b.feed(fragment)
    b.close()
    return b.root


def plain_text(node):
    out = []
    for c in node.children:
        if isinstance(c, Text):
            out.append(c.value)
        else:
            out.append(plain_text(c))
    return "".join(out)


def clean(s):
    s = s.replace("\xa0", " ").replace("\r", " ").replace("\t", " ")
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)
    return s


def x(s):
    return xml_escape(clean(s), {'"': "&quot;"})


def has_class(node, name):
    return name in (node.attrs.get("class") or "").split()


def has_block_child(node):
    return any(not isinstance(c, Text) and c.tag in BLOCK_TAGS for c in node.children)


# ---------- OOXML ----------
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


class Doc:
    def __init__(self, title, subtitle):
        self.body = []
        self.rels = []
        self._rel_map = {}
        self.title = title
        self.subtitle = subtitle
        self._p()
        self._p(title, style="Title")
        if subtitle:
            self._p(subtitle, style="Subtitle")
        self._p()

    def rel(self, target):
        # rId1 固定给 styles.xml，外链从 rId2 起；同一 URL 复用同一个 rId
        if target in self._rel_map:
            return self._rel_map[target]
        rid = "rId%d" % (len(self.rels) + 2)
        self.rels.append((rid, target))
        self._rel_map[target] = rid
        return rid

    def _p(self, text="", style=None, bold=False, italic=False, strike=False,
           mono=False, highlight=False, shading=None, border=False, align=None,
           hyperlink=None, runs=None):
        pr = []
        if style:
            pr.append('<w:pStyle w:val="%s"/>' % style)
        if align:
            pr.append('<w:jc w:val="%s"/>' % align)
        if shading:
            pr.append('<w:shd w:val="clear" w:color="auto" w:fill="%s"/>' % shading)
        if border:
            pr.append('<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="D9D4CC"/></w:pBdr>')
        ppr = "<w:pPr>%s</w:pPr>" % "".join(pr) if pr else ""
        if runs is None:
            runs = [(text, bold, italic, strike, mono, highlight, hyperlink)] if text else []
        content = []
        for t, b, i, s, m, h, link in runs:
            if not t:
                continue
            rpr = []
            if m:
                rpr.append('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:eastAsia="Microsoft YaHei"/>')
            if b:
                rpr.append("<w:b/>")
            if i:
                rpr.append("<w:i/>")
            if s:
                rpr.append("<w:strike/>")
            if h:
                rpr.append('<w:highlight w:val="yellow"/>')
            if m and not shading:
                rpr.append('<w:shd w:val="clear" w:color="auto" w:fill="F2EFEA"/>')
            rpr_s = "<w:rPr>%s</w:rPr>" % "".join(rpr) if rpr else ""
            parts = []
            for k, seg in enumerate(t.split("\n")):
                if k:
                    parts.append("<w:br/>")
                parts.append("<w:t xml:space=\"preserve\">%s</w:t>" % x(seg))
            run = "<w:r>%s%s</w:r>" % (rpr_s, "".join(parts))
            if link and link.startswith("EXT:"):
                rid = self.rel(link[4:])
                content.append('<w:hyperlink r:id="%s">%s</w:hyperlink>' % (rid, run))
            else:
                content.append(run)
        self.body.append("<w:p>%s%s</w:p>" % (ppr, "".join(content)))

    def table(self, rows):
        if not rows:
            return
        grid = "<w:tblGrid>%s</w:tblGrid>" % "".join("<w:gridCol w:w=\"%d\"/>" % (9630 // len(rows[0])) for _ in rows[0])
        trs = []
        for ri, row in enumerate(rows):
            cells = []
            for cell in row:
                shade = '<w:shd w:val="clear" w:color="auto" w:fill="F2EFEA"/>' if ri == 0 else ""
                p = '<w:p><w:pPr><w:spacing w:before="40" w:after="40"/></w:pPr><w:r><w:rPr>%s%s</w:rPr><w:t xml:space="preserve">%s</w:t></w:r></w:p>' % (
                    "<w:b/>" if ri == 0 else "",
                    '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Microsoft YaHei"/>',
                    x(clean(cell)))
                cells.append('<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/>%s</w:tcPr>%s</w:tc>' % (
                    9630 // len(row), shade, p))
            trs.append("<w:tr>%s</w:tr>" % "".join(cells))
        borders = (
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="C9C3B8"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="C9C3B8"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="C9C3B8"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="C9C3B8"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E3DED6"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E3DED6"/>'
            '</w:tblBorders>')
        self.body.append(
            '<w:tbl><w:tblPr><w:tblW w:w="9630" w:type="dxa"/>%s'
            '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
            '<w:bottom w:w="60" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'
            '</w:tblPr>%s%s</w:tbl>' % (borders, grid, "".join(trs)))
        self._p()

    def document_xml(self):
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="%s" xmlns:r="%s"><w:body>%s'
            '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
            'w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
            '</w:body></w:document>' % (W_NS, R_NS, "".join(self.body)))

    def styles_xml(self):
        def st(sid, name, size, bold=False, color="1E1B18", before=0, after=80, outline=None):
            b = "<w:b/><w:bCs/>" if bold else ""
            ol = '<w:outlineLvl w:val="%d"/>' % outline if outline is not None else ""
            return (
                '<w:style w:type="paragraph" w:styleId="%s"><w:name w:val="%s"/>'
                '<w:basedOn w:val="Normal"/><w:pPr><w:spacing w:before="%d" w:after="%d"/>'
                '<w:keepNext/>%s</w:pPr><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" '
                'w:eastAsia="Microsoft YaHei"/>%s<w:color w:val="%s"/><w:sz w:val="%d"/>'
                '<w:szCs w:val="%d"/></w:rPr></w:style>'
                % (sid, name, before, after, ol, b, color, size * 2, size * 2))
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:styles xmlns:w="%s">'
            '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" '
            'w:eastAsia="Microsoft YaHei"/><w:sz w:val="21"/><w:szCs w:val="21"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:line="288" w:lineRule="auto" w:before="0" w:after="80"/>'
            '</w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
            '%s%s%s%s%s%s'
            '</w:styles>' % (
                W_NS,
                st("Title", "Title", 22, True, "1E1B18", 0, 100),
                st("Subtitle", "Subtitle", 9.5, False, "6B655D", 0, 160),
                st("Heading1", "heading 1", 16, True, "1E1B18", 260, 100, 0),
                st("Heading2", "heading 2", 13, True, "B83A2D", 220, 90, 1),
                st("Heading3", "heading 3", 11, True, "1E1B18", 160, 70, 2),
                st("Heading4", "heading 4", 10.5, True, "1E1B18", 120, 60, 3),
            ))

    def rels_xml(self):
        items = ['<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>']
        for rid, target in self.rels:
            items.append('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="%s" TargetMode="External"/>' % (
                rid, x(target)))
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="%s">%s</Relationships>' % (REL_NS, "".join(items)))

    def save(self, path):
        ct = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
            '</Types>')
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
            '</Relationships>' % REL_NS)
        core = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dc:title>%s</dc:title><dc:creator>面试抱佛脚</dc:creator></cp:coreProperties>' % x(self.title))
        app = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
            '<Application>面试抱佛脚</Application></Properties>')
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", ct)
            z.writestr("_rels/.rels", root_rels)
            z.writestr("word/document.xml", self.document_xml())
            z.writestr("word/_rels/document.xml.rels", self.rels_xml())
            z.writestr("word/styles.xml", self.styles_xml())
            z.writestr("docProps/core.xml", core)
            z.writestr("docProps/app.xml", app)


# ---------- HTML -> OOXML 递归渲染 ----------
def inline_runs(node, state=None):
    """返回 [(text, bold, italic, strike, mono, highlight, rel_id), ...]"""
    state = state or {"b": False, "i": False, "s": False, "m": False, "h": False}
    tag = node.tag
    st = dict(state)
    if tag in ("b", "strong") or has_class(node, "k") or has_class(node, "key") or has_class(node, "tdate"):
        st["b"] = True
    if tag in ("i", "em"):
        st["i"] = True
    if tag == "del":
        st["s"] = True
    if tag in ("code", "pre"):
        st["m"] = True
    if tag == "mark":
        st["h"] = True

    link = None
    if tag == "a":
        href = (node.attrs.get("href") or "").strip()
        if href.startswith(("http://", "https://", "mailto:")):
            link = "EXT:" + html.unescape(href)

    out = []
    for c in node.children:
        if isinstance(c, Text):
            t = clean(c.value)
            if t:
                out.append([t, st["b"], st["i"], st["s"], st["m"], st["h"], link])
        elif c.tag in SKIP_TAGS or has_class(c, "toolbar") or has_class(c, "pk-tip"):
            continue
        elif c.tag == "br":
            if out:
                out[-1][0] += "\n"
        else:
            for r in inline_runs(c, st):
                if link and r[6] is None:
                    r = r[:6] + (link,)
                out.append(r)
    return [tuple(r) for r in out]


def render(doc, node, list_depth=0):
    for c in node.children:
        if isinstance(c, Text):
            t = clean(c.value)
            if t.strip():
                doc._p(t.strip())
            continue
        tag = c.tag
        if tag in SKIP_TAGS or has_class(c, "toolbar") or has_class(c, "pk-tip") or has_class(c, "searchbar"):
            continue
        if tag in ("ul", "ol"):
            ordered = tag == "ol"
            idx = 0
            for li in c.children:
                if not isinstance(li, Text) and li.tag == "li":
                    idx += 1
                    prefix = ("%d. " % idx) if ordered else "• "
                    runs = inline_runs(li)
                    if runs:
                        runs[0] = (prefix + runs[0][0],) + runs[0][1:]
                        doc._p(runs=runs)
                    else:
                        render(doc, li, list_depth + 1)
            continue
        if tag == "table":
            rows = []
            for tr in c.children:
                if isinstance(tr, Text) or tr.tag != "tr":
                    continue
                row = []
                for td in tr.children:
                    if isinstance(td, Text) or td.tag not in ("td", "th"):
                        continue
                    row.append(clean(plain_text(td)).strip())
                if row:
                    rows.append(row)
            doc.table(rows)
            continue
        if tag == "hr":
            doc._p(border=True)
            continue
        if tag == "summary":
            t = clean(plain_text(c)).strip()
            if t:
                doc._p(t, style="Heading3", shading="F2EFEA")
            continue
        if tag in HEADING_LEVEL:
            t = clean(plain_text(c)).strip()
            if t:
                doc._p(t, style="Heading%d" % HEADING_LEVEL[tag])
            continue
        if tag == "blockquote":
            runs = inline_runs(c)
            if runs:
                doc._p(runs=runs, shading="F7F5F1")
            else:
                render(doc, c, list_depth)
            continue
        if tag in ("p", "pre"):
            runs = inline_runs(c)
            if runs:
                doc._p(runs=runs, mono=(tag == "pre"))
            continue
        if tag in ("div", "li", "details", "section", "article", "header", "footer", "figure", "figcaption", "tbody", "thead", "tr", "span", "a", "b", "strong", "em", "i", "del", "code", "mark", "body", "root"):
            if has_block_child(c) or tag in ("details", "section", "article", "body", "root"):
                render(doc, c, list_depth)
            else:
                runs = inline_runs(c)
                if runs:
                    doc._p(runs=runs)
            continue
        runs = inline_runs(c)
        if runs:
            doc._p(runs=runs)


def extract_panel(main_html, pid):
    m = re.search(r'<section\b[^>]*\bid="%s"[^>]*>(.*?)</section>' % re.escape(pid), main_html, re.S | re.I)
    return m.group(1) if m else None


def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return clean(html.unescape(s)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True, help="面试准备主单页 HTML")
    ap.add_argument("--out-dir", default=None, help="输出目录，默认与 HTML 同目录")
    args = ap.parse_args()

    src = args.html
    if not os.path.isfile(src):
        print("ERROR: 找不到主单页 %s" % src, file=sys.stderr)
        sys.exit(2)
    main_html = open(src, encoding="utf-8").read()
    out_dir = args.out_dir or os.path.dirname(os.path.abspath(src))
    os.makedirs(out_dir, exist_ok=True)

    stem = os.path.splitext(os.path.basename(src))[0]
    m = re.match(r"^面试准备-(.+)-(\d{8})$", stem)
    base = "%s-%s" % (m.group(1), m.group(2)) if m else stem

    hm = re.search(r"<header\b[^>]*>(.*?)</header>", main_html, re.S | re.I)
    subtitle = ("面试准备随身版 · " + strip_html(hm.group(1))[:180]) if hm else "面试准备随身版 · 由「面试抱佛脚」生成"

    for pid, label in (("pack", "资料全文"), ("cheat", "考前小抄")):
        fragment = extract_panel(main_html, pid)
        if fragment is None:
            print("ERROR: 主单页里找不到 #%s 区块" % pid, file=sys.stderr)
            sys.exit(3)
        doc = Doc("%s · %s" % (label, base), subtitle)
        render(doc, parse(fragment))
        out = os.path.join(out_dir, "%s-%s.docx" % (label, base))
        doc.save(out)
        print("OK: %s (%d 段落, %d 外链, %d bytes)" % (
            os.path.basename(out), doc.document_xml().count("<w:p>"), len(doc.rels), os.path.getsize(out)))


if __name__ == "__main__":
    main()
