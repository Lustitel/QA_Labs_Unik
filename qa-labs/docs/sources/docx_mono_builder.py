"""Единый строгий монохромный конструктор `.docx` под Google Docs (A4, Calibri, #000000)."""

from __future__ import annotations

import math
import re
import zipfile
from pathlib import Path
from typing import Iterable, Sequence
from xml.etree import ElementTree as ET

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

# Геометрия A4 (см)
PAGE_WIDTH_CM = 21.0
PAGE_HEIGHT_CM = 29.7
MARGIN_TOP_CM = 1.3
MARGIN_BOTTOM_CM = 1.3
MARGIN_LEFT_CM = 1.5
MARGIN_RIGHT_CM = 1.5
USABLE_WIDTH_CM = round(PAGE_WIDTH_CM - MARGIN_LEFT_CM - MARGIN_RIGHT_CM, 4)   # 18.0 см
USABLE_HEIGHT_CM = round(PAGE_HEIGHT_CM - MARGIN_TOP_CM - MARGIN_BOTTOM_CM, 4) # 27.1 см

# Строгая монохромная палитра
FONT_TEXT = "Calibri"
FONT_MONO = "Consolas"
COLOR_BLACK = "000000"
COLOR_HEADER_FILL = "EDEDED"
COLOR_BODY_FILL = "FFFFFF"
COLOR_BORDER = "BFBFBF"
ALLOWED_FILLS = {COLOR_HEADER_FILL, COLOR_BODY_FILL}

# Запрещённые слова-паразиты и служебный мусор (проверка без учёта регистра)
FORBIDDEN_WORDS = (
    "быстро",
    "корректно",
    "удобно",
    "правильно",
    "и т.д.",
    "и т.п.",
    "чистовая версия",
    "аудит пройден",
    "qa-labs",
    "tasks/lab",
    "слайд",
)

# XML namespaces
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
DC_NS = "http://purl.org/dc/elements/1.1/"
CP_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DCTERMS_NS = "http://purl.org/dc/terms/"
NS = {"w": W_NS, "wp": WP_NS, "dc": DC_NS, "cp": CP_NS, "dcterms": DCTERMS_NS}

CM_TO_DXA = 566.9291338583
EMU_PER_CM = 360000.0
PT_TO_CM = 2.54 / 72.0

_THEME_COLOR_ATTRS = ("themeColor", "themeShade", "themeTint")
_THEME_FONT_ATTRS = ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme")


def _cm_to_dxa(cm: float) -> int:
    return int(round(cm * CM_TO_DXA))


def _set_rfonts(rPr: OxmlElement, font_name: str) -> None:
    """Принудительно задаёт w:rFonts (ascii/hAnsi/cs/eastAsia) без *Theme атрибутов."""
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in _THEME_FONT_ATTRS:
        qn_attr = qn(f"w:{attr}")
        if qn_attr in rFonts.attrib:
            del rFonts.attrib[qn_attr]
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)
    rFonts.set(qn("w:eastAsia"), font_name)


def _set_color_black(rPr: OxmlElement, hex_color: str = COLOR_BLACK) -> None:
    """Задаёт w:color w:val="000000" и удаляет themeColor/themeShade/themeTint."""
    color = rPr.find(qn("w:color"))
    if color is None:
        color = OxmlElement("w:color")
        rPr.append(color)
    for attr in _THEME_COLOR_ATTRS:
        qn_attr = qn(f"w:{attr}")
        if qn_attr in color.attrib:
            del color.attrib[qn_attr]
    color.set(qn("w:val"), hex_color)


def _set_size_half_pts(rPr: OxmlElement, size_pt: float) -> None:
    half_pts = str(int(round(size_pt * 2)))
    for tag in ("w:sz", "w:szCs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rPr.append(el)
        el.set(qn("w:val"), half_pts)


def _set_bold(rPr: OxmlElement, bold: bool) -> None:
    for tag in ("w:b", "w:bCs"):
        existing = rPr.find(qn(tag))
        if bold:
            if existing is None:
                rPr.append(OxmlElement(tag))
            elif qn("w:val") in existing.attrib:
                del existing.attrib[qn("w:val")]
        else:
            if existing is not None:
                rPr.remove(existing)


def _strip_theme_and_borders_from_style(style_el: OxmlElement) -> None:
    """Удаляет themeColor/themeShade/themeTint, *Theme шрифты, pBdr и shd со стиля."""
    rPr = style_el.find(qn("w:rPr"))
    if rPr is not None:
        color = rPr.find(qn("w:color"))
        if color is not None:
            for attr in _THEME_COLOR_ATTRS:
                qn_attr = qn(f"w:{attr}")
                if qn_attr in color.attrib:
                    del color.attrib[qn_attr]
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is not None:
            for attr in _THEME_FONT_ATTRS:
                qn_attr = qn(f"w:{attr}")
                if qn_attr in rFonts.attrib:
                    del rFonts.attrib[qn_attr]
    pPr = style_el.find(qn("w:pPr"))
    if pPr is not None:
        for tag in ("w:pBdr", "w:shd"):
            node = pPr.find(qn(tag))
            if node is not None:
                pPr.remove(node)


def _ensure_pPr(style_or_p_el: OxmlElement) -> OxmlElement:
    pPr = style_or_p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        style_or_p_el.append(pPr)
    return pPr


def _ensure_rPr(style_or_r_el: OxmlElement) -> OxmlElement:
    rPr = style_or_r_el.find(qn("w:rPr"))
    if rPr is None:
        rPr = OxmlElement("w:rPr")
        style_or_r_el.append(rPr)
    return rPr


def _set_run_font(
    run,
    font_name: str = FONT_TEXT,
    size_pt: float = 11.0,
    bold: bool = False,
    italic: bool = False,
    hex_color: str = COLOR_BLACK,
) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor.from_string(hex_color)
    rPr = _ensure_rPr(run._r)
    _set_rfonts(rPr, font_name)
    _set_size_half_pts(rPr, size_pt)
    _set_color_black(rPr, hex_color)
    _set_bold(rPr, bold)


def _configure_doc_defaults(doc: Document) -> None:
    styles_el = doc.styles.element
    doc_defaults = styles_el.find(qn("w:docDefaults"))
    if doc_defaults is None:
        return
    rPr_default = doc_defaults.find(qn("w:rPrDefault"))
    if rPr_default is not None:
        rPr = _ensure_rPr(rPr_default)
        _set_rfonts(rPr, FONT_TEXT)
        _set_size_half_pts(rPr, 11.0)
        _set_color_black(rPr, COLOR_BLACK)


def _configure_normal_style(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = FONT_TEXT
    normal.font.size = Pt(11.0)
    normal.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    pf = normal.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = 1.08

    st_el = normal.element
    _strip_theme_and_borders_from_style(st_el)
    rPr = _ensure_rPr(st_el)
    _set_rfonts(rPr, FONT_TEXT)
    _set_size_half_pts(rPr, 11.0)
    _set_color_black(rPr, COLOR_BLACK)


def _configure_heading_styles(doc: Document) -> None:
    """Переопределяет Heading 1–3 в styles.xml под дерево навигации Google Docs."""
    specs = (
        ("Heading 1", 13.0, 0, 0.0, 4.0),
        ("Heading 2", 11.5, 1, 9.0, 3.0),
        ("Heading 3", 11.0, 2, 6.0, 2.0),
    )
    styles_el = doc.styles.element
    by_id = {el.get(qn("w:styleId")): el for el in styles_el.findall(qn("w:style"))}

    for name, size_pt, outline_lvl, before_pt, after_pt in specs:
        st = doc.styles[name]
        st.font.name = FONT_TEXT
        st.font.size = Pt(size_pt)
        st.font.bold = True
        st.font.italic = False
        st.font.color.rgb = RGBColor(0x00, 0x00, 0x00)

        pf = st.paragraph_format
        pf.space_before = Pt(before_pt)
        pf.space_after = Pt(after_pt)
        pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        pf.line_spacing = 1.08
        pf.keep_with_next = True

        st_el = st.element
        _strip_theme_and_borders_from_style(st_el)

        rPr = _ensure_rPr(st_el)
        _set_rfonts(rPr, FONT_TEXT)
        _set_size_half_pts(rPr, size_pt)
        _set_color_black(rPr, COLOR_BLACK)
        _set_bold(rPr, True)

        # Явный outlineLvl и keepNext в pPr стиля
        pPr = _ensure_pPr(st_el)
        for tag in ("w:pBdr", "w:shd", "w:outlineLvl"):
            old = pPr.find(qn(tag))
            if old is not None:
                pPr.remove(old)
        ol = OxmlElement("w:outlineLvl")
        ol.set(qn("w:val"), str(outline_lvl))
        pPr.append(ol)
        if pPr.find(qn("w:keepNext")) is None:
            pPr.append(OxmlElement("w:keepNext"))

        # Чистка связанного символьного стиля (Heading N Char), если он есть
        link_el = st_el.find(qn("w:link"))
        if link_el is not None:
            linked = by_id.get(link_el.get(qn("w:val")))
            if linked is not None:
                _strip_theme_and_borders_from_style(linked)
                lrPr = _ensure_rPr(linked)
                _set_rfonts(lrPr, FONT_TEXT)
                _set_size_half_pts(lrPr, size_pt)
                _set_color_black(lrPr, COLOR_BLACK)
                _set_bold(lrPr, True)


def _clear_header_footer(hf) -> None:
    hf.is_linked_to_previous = False
    el = hf._element
    for child in list(el):
        el.remove(child)
    # Один пустой абзац (обязателен по схеме OOXML для header/footer)
    p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    spacing = OxmlElement("w:spacing")
    spacing.set(qn("w:before"), "0")
    spacing.set(qn("w:after"), "0")
    pPr.append(spacing)
    p.append(pPr)
    el.append(p)


def create_mono_document(title: str = "") -> Document:
    """Создаёт пустой документ A4 с монохромными стилями и пустыми колонтитулами."""
    doc = Document()

    section = doc.sections[0]
    section.page_width = Cm(PAGE_WIDTH_CM)
    section.page_height = Cm(PAGE_HEIGHT_CM)
    section.top_margin = Cm(MARGIN_TOP_CM)
    section.bottom_margin = Cm(MARGIN_BOTTOM_CM)
    section.left_margin = Cm(MARGIN_LEFT_CM)
    section.right_margin = Cm(MARGIN_RIGHT_CM)
    section.header_distance = Cm(0.5)
    section.footer_distance = Cm(0.5)
    section.different_first_page_header_footer = False

    _clear_header_footer(section.header)
    _clear_header_footer(section.footer)

    _configure_doc_defaults(doc)
    _configure_normal_style(doc)
    _configure_heading_styles(doc)
    clean_core_props(doc, title=title)
    return doc


def clean_core_props(doc: Document, title: str = "") -> None:
    """Очищает docProps/core.xml, оставляя author='Кабанов А.А.'."""
    props = doc.core_properties
    props.author = "Кабанов А.А."
    props.title = title
    props.last_modified_by = ""
    props.comments = ""
    props.keywords = ""
    props.category = ""
    props.subject = ""


def add_heading(doc: Document, text: str, level: int = 1):
    """Добавляет заголовок строго через doc.add_heading(text, level=1/2/3)."""
    if level not in (1, 2, 3):
        raise ValueError(f"Поддерживаются только уровни 1–3, получено: {level}")
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        rPr = run._r.find(qn("w:rPr"))
        if rPr is not None:
            color = rPr.find(qn("w:color"))
            if color is not None:
                for attr in _THEME_COLOR_ATTRS:
                    if qn(f"w:{attr}") in color.attrib:
                        del color.attrib[qn(f"w:{attr}")]
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is not None:
                for attr in _THEME_FONT_ATTRS:
                    if qn(f"w:{attr}") in rFonts.attrib:
                        del rFonts.attrib[qn(f"w:{attr}")]
    return p


def _append_rich_runs(
    paragraph,
    text: str,
    size_pt: float = 11.0,
    base_bold: bool = False,
    base_italic: bool = False,
) -> None:
    """Поддерживает простую инлайн-разметку **bold** и `code` без цветов."""
    pattern = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos : m.start()])
            _set_run_font(r, FONT_TEXT, size_pt, bold=base_bold, italic=base_italic)
        token = m.group(0)
        if token.startswith("**") and token.endswith("**"):
            r = paragraph.add_run(token[2:-2])
            _set_run_font(r, FONT_TEXT, size_pt, bold=True, italic=base_italic)
        else:
            code_size = max(size_pt - 1.0, 8.5)
            r = paragraph.add_run(token[1:-1])
            _set_run_font(r, FONT_MONO, code_size, bold=base_bold, italic=False)
        pos = m.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        _set_run_font(r, FONT_TEXT, size_pt, bold=base_bold, italic=base_italic)


def add_body_p(
    doc: Document,
    text: str,
    *,
    space_before_pt: float = 0.0,
    space_after_pt: float = 3.0,
    line_spacing: float = 1.08,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    size_pt: float = 11.0,
    bold: bool = False,
    italic: bool = False,
    keep_with_next: bool = False,
    left_indent_cm: float = 0.0,
    first_line_indent_cm: float = 0.0,
):
    p = doc.add_paragraph()
    p.style = doc.styles["Normal"]
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before_pt)
    pf.space_after = Pt(space_after_pt)
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep_with_next
    if left_indent_cm:
        pf.left_indent = Cm(left_indent_cm)
    if first_line_indent_cm:
        pf.first_line_indent = Cm(first_line_indent_cm)
    _append_rich_runs(p, text, size_pt=size_pt, base_bold=bold, base_italic=italic)
    return p


def add_dash_item(
    doc: Document,
    text: str,
    *,
    indent_cm: float = 0.5,
    space_after_pt: float = 2.5,
    size_pt: float = 11.0,
):
    """Обычный дефисный абзац ('— ') без маркеров ▪ и цветных буллитов."""
    return add_body_p(
        doc,
        f"— {text}",
        space_before_pt=0.0,
        space_after_pt=space_after_pt,
        size_pt=size_pt,
        left_indent_cm=indent_cm,
        first_line_indent_cm=-indent_cm,
    )


def add_numbered_item(
    doc: Document,
    number: int,
    text: str,
    *,
    indent_cm: float = 0.55,
    space_after_pt: float = 2.5,
    size_pt: float = 11.0,
):
    """Обычный нумерованный абзац ('1. ') без автосписков со скрытыми стилями."""
    return add_body_p(
        doc,
        f"{number}. {text}",
        space_before_pt=0.0,
        space_after_pt=space_after_pt,
        size_pt=size_pt,
        left_indent_cm=indent_cm,
        first_line_indent_cm=-indent_cm,
    )


def add_figure(
    doc: Document,
    image_path: str | Path,
    width_cm: float = 15.5,
    caption: str | None = None,
    space_before_pt: float = 2.0,
    space_after_pt: float = 3.0,
):
    """Вставляет PNG по центру с фиксированной шириной и опциональной подписью."""
    img_path = Path(image_path)
    if width_cm > USABLE_WIDTH_CM:
        raise ValueError(f"Ширина рисунка {width_cm} см > {USABLE_WIDTH_CM} см")
    p = doc.add_paragraph()
    p.style = doc.styles["Normal"]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(space_before_pt)
    pf.space_after = Pt(1.5 if caption else space_after_pt)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pf.keep_with_next = bool(caption)
    run = p.add_run()
    run.add_picture(str(img_path), width=Cm(width_cm))

    if caption:
        add_body_p(
            doc,
            caption,
            space_before_pt=0.0,
            space_after_pt=space_after_pt,
            line_spacing=1.05,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            size_pt=9.0,
            italic=True,
        )
    return p


def _apply_table_geometry_and_borders(
    table,
    col_widths_cm: Sequence[float],
    *,
    pad_top_dxa: int = 35,
    pad_bottom_dxa: int = 35,
    pad_left_dxa: int = 70,
    pad_right_dxa: int = 70,
    border_hex: str = COLOR_BORDER,
    border_sz: str = "4",
) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    col_dxa = [_cm_to_dxa(w) for w in col_widths_cm]
    total_dxa = sum(col_dxa)

    tbl = table._tbl
    tblPr = tbl.find(qn("w:tblPr"))
    if tblPr is None:
        tblPr = OxmlElement("w:tblPr")
        tbl.insert(0, tblPr)

    # Убираем встроенный стиль таблицы, чтобы не просочились цвета Word/Google Docs
    for tag in ("w:tblStyle", "w:tblW", "w:tblLayout", "w:tblBorders", "w:tblCellMar"):
        existing = tblPr.find(qn(tag))
        if existing is not None:
            tblPr.remove(existing)

    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)

    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed")
    tblPr.append(tblLayout)

    borders_xml = (
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{border_sz}" w:space="0" w:color="{border_hex}"/>'
        f'  <w:left w:val="single" w:sz="{border_sz}" w:space="0" w:color="{border_hex}"/>'
        f'  <w:bottom w:val="single" w:sz="{border_sz}" w:space="0" w:color="{border_hex}"/>'
        f'  <w:right w:val="single" w:sz="{border_sz}" w:space="0" w:color="{border_hex}"/>'
        f'  <w:insideH w:val="single" w:sz="{border_sz}" w:space="0" w:color="{border_hex}"/>'
        f'  <w:insideV w:val="single" w:sz="{border_sz}" w:space="0" w:color="{border_hex}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(parse_xml(borders_xml))

    cell_mar_xml = (
        f'<w:tblCellMar {nsdecls("w")}>'
        f'  <w:top w:w="{pad_top_dxa}" w:type="dxa"/>'
        f'  <w:left w:w="{pad_left_dxa}" w:type="dxa"/>'
        f'  <w:bottom w:w="{pad_bottom_dxa}" w:type="dxa"/>'
        f'  <w:right w:w="{pad_right_dxa}" w:type="dxa"/>'
        f"</w:tblCellMar>"
    )
    tblPr.append(parse_xml(cell_mar_xml))

    # Фиксируем w:tblGrid/w:gridCol для Google Docs
    old_grid = tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl.remove(old_grid)
    tblGrid = OxmlElement("w:tblGrid")
    for w_dxa in col_dxa:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(w_dxa))
        tblGrid.append(gc)
    tblPr.addnext(tblGrid)


def _set_cell_shading_and_width(cell, width_dxa: int, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("w:tcW", "w:shd"):
        old = tcPr.find(qn(tag))
        if old is not None:
            tcPr.remove(old)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(width_dxa))
    tcW.set(qn("w:type"), "dxa")
    tcPr.append(tcW)
    shd = parse_xml(
        f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>'
    )
    tcPr.append(shd)


def _set_row_flags(row, *, is_header: bool = False, cant_split: bool = True) -> None:
    trPr = row._tr.find(qn("w:trPr"))
    if trPr is None:
        trPr = OxmlElement("w:trPr")
        row._tr.insert(0, trPr)
    if cant_split and trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))
    if is_header and trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def add_mono_table(
    doc: Document,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    col_widths_cm: Sequence[float],
    *,
    alignments: Sequence[WD_ALIGN_PARAGRAPH] | None = None,
    font_size_pt: float = 9.5,
    space_after_pt: float = 3.0,
):
    """Строгая монохромная таблица: шапка #EDEDED, тело #FFFFFF без зебры, рамки #BFBFBF 0.5pt."""
    total_w = sum(col_widths_cm)
    if abs(total_w - USABLE_WIDTH_CM) > 0.05:
        raise ValueError(
            f"Сумма ширин столбцов ({total_w:.2f} см) должна быть равна {USABLE_WIDTH_CM:.1f} см"
        )
    col_dxa = [_cm_to_dxa(w) for w in col_widths_cm]

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    _apply_table_geometry_and_borders(
        table,
        col_widths_cm,
        pad_top_dxa=35,
        pad_bottom_dxa=35,
        pad_left_dxa=70,
        pad_right_dxa=70,
        border_hex=COLOR_BORDER,
        border_sz="4",
    )

    # Шапка
    hdr_row = table.rows[0]
    _set_row_flags(hdr_row, is_header=True, cant_split=True)
    for j, text in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading_and_width(cell, col_dxa[j], COLOR_HEADER_FILL)
        p = cell.paragraphs[0]
        p.style = doc.styles["Normal"]
        p.alignment = alignments[j] if alignments else WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        pf.line_spacing = 1.05
        r = p.add_run(str(text))
        _set_run_font(r, FONT_TEXT, font_size_pt, bold=True)

    # Тело (строго #FFFFFF без зебры)
    for i, row_data in enumerate(rows):
        row = table.rows[i + 1]
        _set_row_flags(row, is_header=False, cant_split=True)
        for j, text in enumerate(row_data):
            cell = row.cells[j]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            _set_cell_shading_and_width(cell, col_dxa[j], COLOR_BODY_FILL)
            p = cell.paragraphs[0]
            p.style = doc.styles["Normal"]
            p.alignment = alignments[j] if alignments else WD_ALIGN_PARAGRAPH.LEFT
            pf = p.paragraph_format
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
            pf.line_spacing = 1.05
            _append_rich_runs(p, str(text), size_pt=font_size_pt)

    if space_after_pt > 0:
        sp = doc.add_paragraph()
        sp.style = doc.styles["Normal"]
        spf = sp.paragraph_format
        spf.space_before = Pt(0)
        spf.space_after = Pt(space_after_pt)
        spf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        spf.line_spacing = Pt(1)
    return table


def add_trace_box(
    doc: Document,
    lines: Iterable[str],
    *,
    width_cm: float = USABLE_WIDTH_CM,
    font_size_pt: float = 9.0,
    space_after_pt: float = 3.0,
):
    """Одноячеечная таблица для стектрейса: фон #FFFFFF, рамка #BFBFBF 0.5pt, Consolas 9pt."""
    w_dxa = _cm_to_dxa(width_cm)
    table = doc.add_table(rows=1, cols=1)
    _apply_table_geometry_and_borders(
        table,
        [width_cm],
        pad_top_dxa=55,
        pad_bottom_dxa=55,
        pad_left_dxa=90,
        pad_right_dxa=90,
        border_hex=COLOR_BORDER,
        border_sz="4",
    )
    row = table.rows[0]
    _set_row_flags(row, is_header=False, cant_split=True)
    cell = row.cells[0]
    cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    _set_cell_shading_and_width(cell, w_dxa, COLOR_BODY_FILL)

    clean_lines = [ln.replace("\t", "    ") for ln in lines]
    for idx, line_text in enumerate(clean_lines):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        p.style = doc.styles["Normal"]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        pf.line_spacing = 1.0
        r = p.add_run(line_text)
        _set_run_font(r, FONT_MONO, font_size_pt, bold=False)

    if space_after_pt > 0:
        sp = doc.add_paragraph()
        sp.style = doc.styles["Normal"]
        spf = sp.paragraph_format
        spf.space_before = Pt(0)
        spf.space_after = Pt(space_after_pt)
        spf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        spf.line_spacing = Pt(1)
    return table


# ---------------------------------------------------------------------------
# Аналитический расчёт высоты / страниц и строгий XML-аудит
# ---------------------------------------------------------------------------

def _estimate_wrapped_lines(text: str, avail_width_cm: float, font_size_pt: float, is_mono: bool) -> int:
    if not text:
        return 1
    # Средняя ширина символа в см: Consolas ≈ 0.55 * em, Calibri ≈ 0.48 * em
    char_w_cm = (0.55 if is_mono else 0.48) * font_size_pt * PT_TO_CM
    max_chars = max(1, int(avail_width_cm / char_w_cm))
    total_lines = 0
    for hard_line in text.split("\n"):
        if not hard_line:
            total_lines += 1
            continue
        if len(hard_line) <= max_chars:
            total_lines += 1
            continue
        # Перенос по словам (если слово длиннее max_chars — принудительный разрыв)
        cur_len = 0
        lines_here = 1
        words = re.split(r"(\s+)", hard_line)
        for tok in words:
            if not tok:
                continue
            if cur_len == 0:
                if len(tok) <= max_chars:
                    cur_len = len(tok)
                else:
                    lines_here += (len(tok) - 1) // max_chars
                    cur_len = ((len(tok) - 1) % max_chars) + 1
            elif cur_len + len(tok) <= max_chars:
                cur_len += len(tok)
            else:
                tok_s = tok.lstrip()
                if not tok_s:
                    continue
                lines_here += 1
                if len(tok_s) <= max_chars:
                    cur_len = len(tok_s)
                else:
                    lines_here += (len(tok_s) - 1) // max_chars
                    cur_len = ((len(tok_s) - 1) % max_chars) + 1
        total_lines += lines_here
    return max(1, total_lines)


def _get_effective_p_metrics(
    p_el: ET.Element,
    style_map: dict[str, dict],
) -> tuple[float, float, float, float, float, bool]:
    """Возвращает (font_pt, line_mult, before_cm, after_cm, indent_cm, keep_next)."""
    pPr = p_el.find(f"{{{W_NS}}}pPr")
    style_id = "Normal"
    if pPr is not None:
        ps = pPr.find(f"{{{W_NS}}}pStyle")
        if ps is not None and ps.get(f"{{{W_NS}}}val"):
            style_id = ps.get(f"{{{W_NS}}}val")
    st = style_map.get(style_id, style_map.get("Normal", {}))

    font_pt = st.get("font_pt", 11.0)
    line_mult = st.get("line_mult", 1.08)
    before_pt = st.get("before_pt", 0.0)
    after_pt = st.get("after_pt", 3.0)
    keep_next = st.get("keep_next", False)
    indent_cm = 0.0

    # Переопределение из прямого pPr
    if pPr is not None:
        sp = pPr.find(f"{{{W_NS}}}spacing")
        if sp is not None:
            if sp.get(f"{{{W_NS}}}before") is not None:
                before_pt = int(sp.get(f"{{{W_NS}}}before")) / 20.0
            if sp.get(f"{{{W_NS}}}after") is not None:
                after_pt = int(sp.get(f"{{{W_NS}}}after")) / 20.0
            if sp.get(f"{{{W_NS}}}line") is not None:
                rule = sp.get(f"{{{W_NS}}}lineRule", "auto")
                val = int(sp.get(f"{{{W_NS}}}line"))
                if rule in ("exact", "atLeast"):
                    # Высота строки в pt -> выражаем через отрицательный маркер
                    line_mult = -(val / 20.0)
                else:
                    line_mult = val / 240.0
        ind = pPr.find(f"{{{W_NS}}}ind")
        if ind is not None and ind.get(f"{{{W_NS}}}left") is not None:
            indent_cm = int(ind.get(f"{{{W_NS}}}left")) / CM_TO_DXA
        kn_el = pPr.find(f"{{{W_NS}}}keepNext")
        if kn_el is not None:
            kn_val = (kn_el.get(f"{{{W_NS}}}val") or "1").lower()
            keep_next = kn_val not in ("0", "false", "off")

    # Размер шрифта из первого непустого run
    for r in p_el.findall(f"{{{W_NS}}}r"):
        t = r.find(f"{{{W_NS}}}t")
        if t is not None and t.text:
            rPr = r.find(f"{{{W_NS}}}rPr")
            if rPr is not None:
                sz = rPr.find(f"{{{W_NS}}}sz")
                if sz is not None and sz.get(f"{{{W_NS}}}val"):
                    font_pt = int(sz.get(f"{{{W_NS}}}val")) / 2.0
                    break

    return font_pt, line_mult, before_pt * PT_TO_CM, after_pt * PT_TO_CM, indent_cm, keep_next


def _estimate_paragraph_height_cm(
    p_el: ET.Element,
    avail_width_cm: float,
    style_map: dict[str, dict],
) -> tuple[float, bool]:
    font_pt, line_mult, before_cm, after_cm, indent_cm, keep_next = _get_effective_p_metrics(
        p_el, style_map
    )
    # Если внутри абзаца есть картинка — берём максимальный wp:extent cy
    max_img_cm = 0.0
    for ext in p_el.findall(f".//{{{WP_NS}}}extent"):
        cy = ext.get("cy")
        if cy:
            max_img_cm = max(max_img_cm, int(cy) / EMU_PER_CM)

    text = "".join(t.text or "" for t in p_el.findall(f".//{{{W_NS}}}t"))
    if max_img_cm > 0 and not text.strip():
        return before_cm + max_img_cm + after_cm, keep_next

    if line_mult < 0:
        # Точная высота строки (используется для 1pt-распорки после таблиц)
        exact_pt = -line_mult
        return before_cm + exact_pt * PT_TO_CM + after_cm, keep_next

    # Проверяем, моноширинный ли абзац (например, строки стектрейса)
    is_mono = False
    runs = p_el.findall(f"{{{W_NS}}}r")
    if runs:
        mono_chars = 0
        total_chars = 0
        for r in runs:
            txt = "".join(t.text or "" for t in r.findall(f"{{{W_NS}}}t"))
            if not txt:
                continue
            total_chars += len(txt)
            rPr = r.find(f"{{{W_NS}}}rPr")
            if rPr is not None:
                rf = rPr.find(f"{{{W_NS}}}rFonts")
                if rf is not None and rf.get(f"{{{W_NS}}}ascii") == FONT_MONO:
                    mono_chars += len(txt)
        if total_chars > 0 and mono_chars / total_chars >= 0.7:
            is_mono = True

    eff_w = max(1.0, avail_width_cm - indent_cm)
    n_lines = _estimate_wrapped_lines(text, eff_w, font_pt, is_mono=is_mono)
    # В Word/Google Docs 1.0x интервал ≈ 1.18–1.20 * font_pt для Calibri/Consolas
    base_line_factor = 1.20 if not is_mono else 1.15
    line_h_cm = font_pt * PT_TO_CM * base_line_factor * line_mult
    return max(max_img_cm, n_lines * line_h_cm) + before_cm + after_cm, keep_next


def audit_and_estimate_pages(docx_path: str | Path) -> dict:
    """Проводит XML-аудит .docx и аналитически оценивает объём в страницах A4."""
    path = Path(docx_path)
    issues: list[str] = []
    checks: list[str] = []

    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        doc_xml = ET.fromstring(zf.read("word/document.xml"))
        styles_xml = ET.fromstring(zf.read("word/styles.xml"))
        core_xml = ET.fromstring(zf.read("docProps/core.xml")) if "docProps/core.xml" in names else None
        hf_files = sorted(n for n in names if re.match(r"word/(header|footer)\d*\.xml$", n))
        hf_texts: list[str] = []
        hf_has_fields = False
        for hf_name in hf_files:
            hf_root = ET.fromstring(zf.read(hf_name))
            txt = "".join(t.text or "" for t in hf_root.findall(f".//{{{W_NS}}}t")).strip()
            if txt:
                hf_texts.append(f"{hf_name}: {txt!r}")
            for instr in hf_root.findall(f".//{{{W_NS}}}instrText"):
                if instr.text and re.search(r"\b(PAGE|NUMPAGES)\b", instr.text):
                    hf_has_fields = True
            for fs in hf_root.findall(f".//{{{W_NS}}}fldSimple"):
                if re.search(r"\b(PAGE|NUMPAGES)\b", fs.get(f"{{{W_NS}}}instr", "")):
                    hf_has_fields = True

    # 1. Геометрия страницы
    sect_pr = doc_xml.find(f".//{{{W_NS}}}sectPr")
    pg_sz = sect_pr.find(f"{{{W_NS}}}pgSz") if sect_pr is not None else None
    pg_mar = sect_pr.find(f"{{{W_NS}}}pgMar") if sect_pr is not None else None
    if pg_sz is not None and pg_mar is not None:
        w_cm = int(pg_sz.get(f"{{{W_NS}}}w")) / CM_TO_DXA
        h_cm = int(pg_sz.get(f"{{{W_NS}}}h")) / CM_TO_DXA
        mt_cm = int(pg_mar.get(f"{{{W_NS}}}top")) / CM_TO_DXA
        mb_cm = int(pg_mar.get(f"{{{W_NS}}}bottom")) / CM_TO_DXA
        ml_cm = int(pg_mar.get(f"{{{W_NS}}}left")) / CM_TO_DXA
        mr_cm = int(pg_mar.get(f"{{{W_NS}}}right")) / CM_TO_DXA
        usable_w = w_cm - ml_cm - mr_cm
        usable_h = h_cm - mt_cm - mb_cm
        checks.append(
            f"Страница: {w_cm:.1f}×{h_cm:.1f} см, поля В/Н {mt_cm:.1f}/{mb_cm:.1f}, "
            f"Л/П {ml_cm:.1f}/{mr_cm:.1f} см (рабочая зона {usable_w:.1f}×{usable_h:.1f} см)"
        )
        if not (abs(w_cm - 21.0) < 0.05 and abs(h_cm - 29.7) < 0.05):
            issues.append(f"Нестандартный размер страницы: {w_cm:.2f}×{h_cm:.2f} см")
        if not (
            abs(mt_cm - 1.3) < 0.05
            and abs(mb_cm - 1.3) < 0.05
            and abs(ml_cm - 1.5) < 0.05
            and abs(mr_cm - 1.5) < 0.05
        ):
            issues.append(f"Отклонение полей: {mt_cm:.2f}/{mb_cm:.2f}/{ml_cm:.2f}/{mr_cm:.2f} см")
    else:
        usable_w, usable_h = USABLE_WIDTH_CM, USABLE_HEIGHT_CM
        issues.append("Не найден sectPr/pgSz/pgMar")

    # 2. Колонтитулы
    if hf_texts or hf_has_fields:
        issues.append(f"Колонтитулы не пустые: texts={hf_texts}, page_fields={hf_has_fields}")
    else:
        checks.append(f"Колонтитулы: пустые, без нумерации страниц (проверено XML: {len(hf_files)})")

    # 3. Стили styles.xml
    style_map: dict[str, dict] = {}
    heading_ids: dict[str, int] = {}
    for st in styles_xml.findall(f"{{{W_NS}}}style"):
        sid = st.get(f"{{{W_NS}}}styleId", "")
        name_el = st.find(f"{{{W_NS}}}name")
        sname = name_el.get(f"{{{W_NS}}}val", "") if name_el is not None else ""
        rPr = st.find(f"{{{W_NS}}}rPr")
        pPr = st.find(f"{{{W_NS}}}pPr")
        font_pt = 11.0
        if rPr is not None:
            sz = rPr.find(f"{{{W_NS}}}sz")
            if sz is not None and sz.get(f"{{{W_NS}}}val"):
                font_pt = int(sz.get(f"{{{W_NS}}}val")) / 2.0
        before_pt, after_pt, line_mult, keep_next, outline_lvl = 0.0, 0.0, 1.08, False, None
        if pPr is not None:
            sp = pPr.find(f"{{{W_NS}}}spacing")
            if sp is not None:
                if sp.get(f"{{{W_NS}}}before"):
                    before_pt = int(sp.get(f"{{{W_NS}}}before")) / 20.0
                if sp.get(f"{{{W_NS}}}after"):
                    after_pt = int(sp.get(f"{{{W_NS}}}after")) / 20.0
                if sp.get(f"{{{W_NS}}}line"):
                    line_mult = int(sp.get(f"{{{W_NS}}}line")) / 240.0
            if pPr.find(f"{{{W_NS}}}keepNext") is not None:
                keep_next = True
            ol = pPr.find(f"{{{W_NS}}}outlineLvl")
            if ol is not None and ol.get(f"{{{W_NS}}}val") is not None:
                outline_lvl = int(ol.get(f"{{{W_NS}}}val"))

        style_map[sid] = {
            "name": sname,
            "font_pt": font_pt,
            "before_pt": before_pt,
            "after_pt": after_pt,
            "line_mult": line_mult,
            "keep_next": keep_next,
            "outline_lvl": outline_lvl,
        }

        if sname in ("heading 1", "heading 2", "heading 3", "Heading 1", "Heading 2", "Heading 3"):
            lvl = int(sname[-1]) - 1
            heading_ids[sid] = lvl
            if outline_lvl != lvl:
                issues.append(f"Стиль {sid}: outlineLvl={outline_lvl}, ожидалось {lvl}")
            if not keep_next:
                issues.append(f"Стиль {sid}: отсутствует keepNext")
            if pPr is not None and pPr.find(f"{{{W_NS}}}pBdr") is not None:
                issues.append(f"Стиль {sid}: обнаружен w:pBdr")
            if rPr is None:
                issues.append(f"Стиль {sid}: отсутствует w:rPr")
            else:
                color = rPr.find(f"{{{W_NS}}}color")
                if color is None or color.get(f"{{{W_NS}}}val", "").upper() != COLOR_BLACK:
                    issues.append(f"Стиль {sid}: цвет не #000000")
                else:
                    for attr in _THEME_COLOR_ATTRS:
                        if color.get(f"{{{W_NS}}}{attr}") is not None:
                            issues.append(f"Стиль {sid}: обнаружен w:{attr}")
                rf = rPr.find(f"{{{W_NS}}}rFonts")
                if rf is None:
                    issues.append(f"Стиль {sid}: отсутствует w:rFonts")
                else:
                    for a in ("ascii", "hAnsi", "cs", "eastAsia"):
                        if rf.get(f"{{{W_NS}}}{a}") != FONT_TEXT:
                            issues.append(f"Стиль {sid}: w:rFonts/@w:{a} != {FONT_TEXT}")
                    for attr in _THEME_FONT_ATTRS:
                        if rf.get(f"{{{W_NS}}}{attr}") is not None:
                            issues.append(f"Стиль {sid}: обнаружен w:{attr}")

    if len(heading_ids) < 3:
        issues.append(f"Найдено стилей Heading 1–3 меньше 3: {heading_ids}")
    else:
        checks.append(
            "Стили Heading 1–3: Calibri, #000000, outlineLvl 0/1/2, keepNext, "
            "без themeColor/themeShade/themeTint и без pBdr"
        )

    # 4. Проверка заливок и цветов в document.xml
    body = doc_xml.find(f"{{{W_NS}}}body")
    fills_found: set[str] = set()
    theme_in_doc = 0
    for shd in body.findall(f".//{{{W_NS}}}shd"):
        fill = (shd.get(f"{{{W_NS}}}fill") or "").upper()
        if fill and fill != "AUTO":
            fills_found.add(fill)
    bad_fills = fills_found - ALLOWED_FILLS
    if bad_fills:
        issues.append(f"Запрещённые заливки в таблицах/абзацах: {sorted(bad_fills)}")
    else:
        checks.append(f"Заливки в document.xml: {sorted(fills_found) or ['(нет)']}")

    for c_el in body.findall(f".//{{{W_NS}}}color"):
        for attr in _THEME_COLOR_ATTRS:
            if c_el.get(f"{{{W_NS}}}{attr}") is not None:
                theme_in_doc += 1
    if theme_in_doc:
        issues.append(f"В document.xml найдено {theme_in_doc} атрибутов themeColor/Shade/Tint")

    # 5. Заголовки в document.xml
    headings_found: list[tuple[str, str]] = []
    for p in body.findall(f"{{{W_NS}}}p"):
        pPr = p.find(f"{{{W_NS}}}pPr")
        sid = "Normal"
        if pPr is not None:
            ps = pPr.find(f"{{{W_NS}}}pStyle")
            if ps is not None and ps.get(f"{{{W_NS}}}val"):
                sid = ps.get(f"{{{W_NS}}}val")
        txt = "".join(t.text or "" for t in p.findall(f".//{{{W_NS}}}t")).strip()
        if sid in heading_ids:
            headings_found.append((sid, txt))
    checks.append(f"Заголовки (Heading 1–3) в теле документа: {len(headings_found)}")

    # 6. docProps/core.xml
    if core_xml is not None:
        creator = (core_xml.findtext(f"{{{DC_NS}}}creator") or "").strip()
        mod_by = (core_xml.findtext(f"{{{CP_NS}}}lastModifiedBy") or "").strip()
        desc = (core_xml.findtext(f"{{{DC_NS}}}description") or "").strip()
        kw = (core_xml.findtext(f"{{{CP_NS}}}keywords") or "").strip()
        cat = (core_xml.findtext(f"{{{CP_NS}}}category") or "").strip()
        subj = (core_xml.findtext(f"{{{DC_NS}}}subject") or "").strip()
        if creator != "Кабанов А.А.":
            issues.append(f"core.xml creator={creator!r}, ожидалось 'Кабанов А.А.'")
        for label, val in (
            ("lastModifiedBy", mod_by),
            ("comments/description", desc),
            ("keywords", kw),
            ("category", cat),
            ("subject", subj),
        ):
            if val:
                issues.append(f"core.xml {label} не пуст: {val!r}")
        checks.append(f"docProps/core.xml: author={creator!r}, служебные поля пустые")
    else:
        issues.append("docProps/core.xml отсутствует")

    # 7. Запрещённые слова и символы-маркеры
    all_text_parts = [t.text or "" for t in body.findall(f".//{{{W_NS}}}t")]
    all_text = " ".join(all_text_parts)
    low_text = all_text.lower()
    forbidden_hits: list[str] = []
    for w in FORBIDDEN_WORDS:
        cnt = low_text.count(w.lower())
        if cnt:
            forbidden_hits.append(f"{w!r}×{cnt}")
    if "▪" in all_text:
        forbidden_hits.append("'▪'")
    if forbidden_hits:
        issues.append(f"Запрещённые слова/символы: {', '.join(forbidden_hits)}")
    else:
        checks.append("Запрещённые слова и символ '▪': 0 вхождений")

    # 8. Аналитический расчёт высоты блоков и страниц
    blocks: list[dict] = []
    for child in body:
        tag = child.tag
        if tag == f"{{{W_NS}}}p":
            h_cm, kn = _estimate_paragraph_height_cm(child, usable_w, style_map)
            txt = "".join(t.text or "" for t in child.findall(f".//{{{W_NS}}}t")).strip()
            has_img = bool(child.findall(f".//{{{WP_NS}}}extent"))
            blocks.append(
                {
                    "kind": "img" if has_img else "p",
                    "label": ("IMG" if has_img else txt[:42]),
                    "height_cm": h_cm,
                    "keep_next": kn,
                }
            )
        elif tag == f"{{{W_NS}}}tbl":
            grid_cols = [
                int(gc.get(f"{{{W_NS}}}w")) / CM_TO_DXA
                for gc in child.findall(f"{{{W_NS}}}tblGrid/{{{W_NS}}}gridCol")
            ]
            tbl_mar = child.find(f"{{{W_NS}}}tblPr/{{{W_NS}}}tblCellMar")
            pad_v_cm = 70 / CM_TO_DXA
            pad_h_cm = 140 / CM_TO_DXA
            if tbl_mar is not None:
                pt_el = tbl_mar.find(f"{{{W_NS}}}top")
                pb_el = tbl_mar.find(f"{{{W_NS}}}bottom")
                pl_el = tbl_mar.find(f"{{{W_NS}}}left")
                pr_el = tbl_mar.find(f"{{{W_NS}}}right")
                if pt_el is not None and pb_el is not None:
                    pad_v_cm = (int(pt_el.get(f"{{{W_NS}}}w")) + int(pb_el.get(f"{{{W_NS}}}w"))) / CM_TO_DXA
                if pl_el is not None and pr_el is not None:
                    pad_h_cm = (int(pl_el.get(f"{{{W_NS}}}w")) + int(pr_el.get(f"{{{W_NS}}}w"))) / CM_TO_DXA
            tbl_h_cm = 0.0
            for tr in child.findall(f"{{{W_NS}}}tr"):
                row_h = 0.0
                tcs = tr.findall(f"{{{W_NS}}}tc")
                for idx, tc in enumerate(tcs):
                    col_w = grid_cols[idx] if idx < len(grid_cols) else usable_w / max(1, len(tcs))
                    cell_avail_w = max(0.8, col_w - pad_h_cm)
                    cell_h = 0.0
                    for cp in tc.findall(f"{{{W_NS}}}p"):
                        ph, _ = _estimate_paragraph_height_cm(cp, cell_avail_w, style_map)
                        cell_h += ph
                    row_h = max(row_h, cell_h + pad_v_cm)
                tbl_h_cm += row_h
            # Компенсация внешних границ таблицы (2 × 0.5pt)
            tbl_h_cm += 1.0 * PT_TO_CM
            blocks.append(
                {
                    "kind": "tbl",
                    "label": f"TBL({len(child.findall(f'{{{W_NS}}}tr'))} rows)",
                    "height_cm": tbl_h_cm,
                    "keep_next": False,
                }
            )

    total_height_cm = sum(b["height_cm"] for b in blocks)
    raw_pages = total_height_cm / usable_h if usable_h > 0 else 0.0

    # Имитация постраничной вёрстки с учётом keepNext (цепочки заголовок+следующий блок)
    pages_used_cm: list[float] = []
    cur = 0.0
    i = 0
    while i < len(blocks):
        group_h = blocks[i]["height_cm"]
        j = i
        while j < len(blocks) - 1 and blocks[j]["keep_next"]:
            j += 1
            group_h += blocks[j]["height_cm"]
        if cur > 0 and cur + group_h > usable_h:
            pages_used_cm.append(cur)
            cur = 0.0
        # Если сама группа помещается — кладём целиком, иначе поблочно
        if group_h <= usable_h:
            cur += group_h
        else:
            for k in range(i, j + 1):
                bh = blocks[k]["height_cm"]
                if cur > 0 and cur + bh > usable_h:
                    pages_used_cm.append(cur)
                    cur = 0.0
                cur += bh
        i = j + 1
    if cur > 0 or not pages_used_cm:
        pages_used_cm.append(cur)

    result = {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "usable_height_cm": usable_h,
        "total_height_cm": round(total_height_cm, 2),
        "raw_pages": round(raw_pages, 2),
        "layout_pages": len(pages_used_cm),
        "pages_cm": [round(x, 2) for x in pages_used_cm],
        "pages_pct": [round(100.0 * x / usable_h, 1) for x in pages_used_cm],
        "headings": headings_found,
        "checks": checks,
        "issues": issues,
    }

    print(f"=== АУДИТ DOCX: {path.name} ({result['size_bytes']} Б) ===")
    for c in checks:
        print(f"[OK] {c}")
    for h_sid, h_txt in headings_found:
        print(f"  • {h_sid}: {h_txt}")
    print(
        f"Высота контента: {result['total_height_cm']:.2f} см / {usable_h:.1f} см → "
        f"{result['raw_pages']:.2f} стр. (с учётом keepNext/картинок: {result['layout_pages']} стр.)"
    )
    for idx, (pcm, ppct) in enumerate(zip(result["pages_cm"], result["pages_pct"]), 1):
        print(f"  Стр. {idx}: {pcm:.2f} / {usable_h:.1f} см ({ppct:.1f}%)")
    if issues:
        print(f"НАЙДЕНЫ ЗАМЕЧАНИЯ ({len(issues)}):")
        for iss in issues:
            print(f"[FAIL] {iss}")
    else:
        print("Замечаний XML-проверки: 0")

    return result
