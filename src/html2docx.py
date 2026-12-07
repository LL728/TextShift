# -*- coding: utf-8 -*-
"""把 report/开题报告.html 重建为 Word（report/开题报告.docx）。

保留章节层级、7 张表、5 张内嵌图、代码仓库链接；图片按原宽高比缩放，不裁剪。
"""
import base64
import io
import os
import sys

from bs4 import BeautifulSoup, NavigableString, Tag
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "report", "开题报告.html")
OUT = os.path.join(ROOT, "report", "开题报告.docx")
if len(sys.argv) >= 3:
    SRC, OUT = sys.argv[1], sys.argv[2]

CN = "宋体"
CN_HEI = "黑体"
EN = "Times New Roman"
SUB_COLOR = RGBColor(0x59, 0x62, 0x6A)
ACCENT = RGBColor(0x1F, 0x4E, 0x79)


def font(run, size=10.5, bold=False, cn=CN, color=None):
    run.font.name = EN
    run.font.size = Pt(size)
    run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    rf.set(qn("w:eastAsia"), cn)
    rf.set(qn("w:ascii"), EN)
    rf.set(qn("w:hAnsi"), EN)


def shade(par, fill):
    ppr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def border_left(par, color="1F4E79", size=12):
    ppr = par._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), str(size))
    left.set(qn("w:space"), "6")
    left.set(qn("w:color"), color)
    bdr.append(left)
    ppr.append(bdr)


def link_run(par, url, text, size=10.5):
    rid = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    hl = OxmlElement("w:hyperlink")
    hl.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    rf.set(qn("w:eastAsia"), CN)
    rf.set(qn("w:ascii"), EN)
    rf.set(qn("w:hAnsi"), EN)
    rpr.append(rf)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size * 2)))
    rpr.append(sz)
    col = OxmlElement("w:color")
    col.set(qn("w:val"), "1F4E79")
    rpr.append(col)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rpr.append(u)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    hl.append(r)
    par._p.append(hl)


def inline(par, node, size=10.5, color=None, bold_all=False):
    """把一段 HTML inline 内容写进段落。"""
    for child in node.children:
        if isinstance(child, NavigableString):
            txt = str(child)
            if not txt.strip():
                continue
            font(par.add_run(txt), size, bold_all, color=color)
        elif not isinstance(child, Tag):
            continue
        elif child.name == "br":
            par.add_run().add_break()
        elif child.name == "a":
            link_run(par, child.get("href", ""), child.get_text(strip=True), size)
        elif child.name in ("b", "strong"):
            for sub in child.children:
                if isinstance(sub, NavigableString):
                    font(par.add_run(str(sub)), size, True, color=color)
                elif isinstance(sub, Tag):
                    font(par.add_run(sub.get_text()), size, True, color=color)
        elif child.name == "code":
            r = par.add_run(child.get_text())
            font(r, size - 0.5, False, cn="Consolas")
        elif child.name in ("span", "em", "small"):
            inline(par, child, size, color, bold_all)
        else:
            font(par.add_run(child.get_text()), size, bold_all, color=color)


def body_par(doc, size=10.5, indent=True, before=0, after=6, align=None, spacing=1.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = spacing
    if indent:
        pf.first_line_indent = Pt(size * 2)
    if align is not None:
        p.alignment = align
    return p


def cells_of(tr):
    out = []
    for td in tr.find_all(["td", "th"], recursive=False):
        out.append((td, int(td.get("rowspan", 1) or 1), int(td.get("colspan", 1) or 1)))
    return out


def add_table(doc, node, no):
    cap = node.find("caption")
    if cap:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        font(p.add_run(f"表 {no}　" + cap.get_text(" ", strip=True).lstrip("表 ")), 9, False, color=SUB_COLOR)

    rows = node.find_all("tr")
    ncol = 0
    for tr in rows:
        ncol = max(ncol, sum(c[2] for c in cells_of(tr)))
    tbl = doc.add_table(rows=len(rows), cols=ncol)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = True

    taken = {}
    for ri, tr in enumerate(rows):
        ci = 0
        for (td, rs, cs) in cells_of(tr):
            while taken.get((ri, ci)):
                ci += 1
            cell = tbl.cell(ri, ci)
            if rs > 1 or cs > 1:
                cell = cell.merge(tbl.cell(ri + rs - 1, ci + cs - 1))
            for r in range(ri, ri + rs):
                for c in range(ci, ci + cs):
                    taken[(r, c)] = True
            cell.text = ""
            par = cell.paragraphs[0]
            par.paragraph_format.space_before = Pt(1)
            par.paragraph_format.space_after = Pt(1)
            par.paragraph_format.line_spacing = 1.15
            inline(par, td, 8.5, bold_all=(td.name == "th"))
            if td.name == "th":
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:fill"), "EFF3F8")
                cell._tc.get_or_add_tcPr().append(shd)
            ci += cs

    hr = tbl.rows[0]
    trPr = hr._tr.get_or_add_trPr()
    rep = OxmlElement("w:tblHeader")
    rep.set(qn("w:val"), "true")
    trPr.append(rep)


def add_figure(doc, node, no):
    img = node.find("img")
    src = img.get("src", "") if img else ""
    if src.startswith("data:image"):
        b64 = src.split(",", 1)[1]
        doc.add_picture(io.BytesIO(base64.b64decode(b64)), width=Cm(15.0))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = node.find("figcaption")
    if cap:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(12)
        font(p.add_run(f"图 {no}　" + cap.get_text(" ", strip=True).lstrip("图 ")), 9, False, color=SUB_COLOR)


def add_list(doc, node):
    ordered = node.name == "ol"
    for i, li in enumerate(node.find_all("li", recursive=False), 1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Cm(0.8)
        pf.first_line_indent = Cm(-0.5)
        pf.space_before = Pt(0)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.45
        font(p.add_run(f"{i}. " if ordered else "· "), 10.5)
        inline(p, li, 10.5)


def build():
    with open(SRC, encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "lxml")
    body = soup.body
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = EN
    st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), CN)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.6)
    sec.top_margin = sec.bottom_margin = Cm(2.5)

    tno = fno = 0
    for el in body.children:
        if not isinstance(el, Tag):
            continue
        cls = " ".join(el.get("class", []))
        if el.name == "h1":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(6)
            inline(p, el, 20, bold_all=True, )
            for r in p.runs:
                font(r, 20, True, CN_HEI)
        elif el.name == "div" and cls == "subtitle":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(10)
            font(p.add_run(el.get_text(strip=True)), 12, False, color=SUB_COLOR)
        elif el.name == "div" and cls == "meta":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(2)
            font(p.add_run("　　".join(s.get_text(strip=True) for s in el.find_all("span"))), 10.5, color=SUB_COLOR)
        elif el.name == "div" and cls == "repo":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(14)
            font(p.add_run("代码仓库："), 9, color=SUB_COLOR)
            a = el.find("a")
            link_run(p, a.get("href"), a.get_text(strip=True), 9)
        elif el.name == "div" and cls == "lead":
            p = body_par(doc, indent=True, before=8, after=14, spacing=1.6)
            inline(p, el, 10.5)
            shade(p, "F5F7FA")
        elif el.name == "div" and cls == "warn":
            p = body_par(doc, indent=True, before=10, after=10, spacing=1.5)
            inline(p, el, 10.5)
            shade(p, "FDF6EC")
            border_left(p, "D98324")
        elif el.name == "div" and cls == "foot":
            p = body_par(doc, indent=False, before=18, after=0, spacing=1.4)
            inline(p, el, 9, color=SUB_COLOR)
        elif el.name == "h2":
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.space_before = Pt(16)
            pf.space_after = Pt(8)
            pf.line_spacing = 1.3
            font(p.add_run(el.get_text(strip=True)), 14, True, CN_HEI, ACCENT)
            border_left(p, "1F4E79", 18)
        elif el.name == "h3":
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.space_before = Pt(10)
            pf.space_after = Pt(4)
            font(p.add_run(el.get_text(strip=True)), 11.5, True, CN_HEI, ACCENT)
        elif el.name == "p":
            p = body_par(doc, before=2, after=6, spacing=1.55)
            inline(p, el, 10.5)
        elif el.name == "table":
            tno += 1
            add_table(doc, el, tno)
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
        elif el.name == "figure":
            fno += 1
            add_figure(doc, el, fno)
        elif el.name in ("ul", "ol"):
            add_list(doc, el)

    doc.save(OUT)
    print(f"[ok] {OUT}")


if __name__ == "__main__":
    build()
