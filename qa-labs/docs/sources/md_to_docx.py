#!/usr/bin/env python3
"""Reusable Markdown-to-DOCX converter tailored for QA lab reports (Labs 2-7).

Compatible with Microsoft Word and Google Docs import.
Usage:
    python md_to_docx.py --input lab2_draft.md --output ../Кабанов_АА_ММБ-304_Лаб2.docx
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

try:
    from PIL import Image
except ImportError:  # pragma: no cover - optional dependency
    Image = None

# Visual theme constants (Word + Google Docs friendly)
BASE_FONT = "Calibri"
CODE_FONT = "Consolas"
BODY_SIZE_PT = 11.0
CODE_SIZE_PT = 9.5
TABLE_FONT_PT = 9.5
CAPTION_FONT_PT = 9.0

PAGE_WIDTH_CM = 21.0
PAGE_HEIGHT_CM = 29.7
MARGIN_CM = 2.0
CONTENT_WIDTH_CM = PAGE_WIDTH_CM - 2 * MARGIN_CM  # 17.0 cm

HEADER_FILL = "D9E2F3"
ALT_ROW_FILL = "F7F9FC"
CODE_BG_FILL = "F5F5F5"
CODE_BORDER_COLOR = "D0D7DE"
TABLE_BORDER_COLOR = "A6B5C8"
HR_COLOR = "BFBFBF"

COLOR_TEXT = RGBColor(0x1F, 0x1F, 0x1F)
COLOR_H1 = RGBColor(0x1F, 0x38, 0x64)
COLOR_H2 = RGBColor(0x2F, 0x54, 0x96)
COLOR_H3 = RGBColor(0x1F, 0x4E, 0x79)
COLOR_H4 = RGBColor(0x33, 0x33, 0x33)
COLOR_CODE = RGBColor(0x1E, 0x1E, 0x1E)
COLOR_MUTED = RGBColor(0x59, 0x59, 0x59)
COLOR_LINK = RGBColor(0x05, 0x63, 0xC1)

# Inline Markdown token pattern (order matters!)
INLINE_PATTERN = re.compile(
    r"(?P<code>`[^`]+`)"
    r"|(?P<link>\[(?P<link_text>[^\]]+)\]\((?P<link_url>[^)]+)\))"
    r"|(?P<bold_italic>\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*)"
    r"|(?P<bold>\*\*(?=\S)(.+?)(?<=\S)\*\*)"
    r"|(?P<italic_star>(?<!\*)\*(?=\S)([^*\n]+?)(?<=\S)\*(?!\*))"
    r"|(?P<italic_under>(?<![\w\\])_(?=\S)([^_\n]+?)(?<=\S)_(?![\w]))"
)

HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
FENCE_RE = re.compile(r"^```([\w+-]*)\s*$")
HR_RE = re.compile(r"^\s*([-*_])\s*\1\s*\1[\s\-*_]*$")
IMAGE_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
CHECKBOX_RE = re.compile(r"^(\s*)[-*+]\s+\[([ xX])\]\s+(.*)$")
BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
ORDERED_RE = re.compile(r"^(\s*)(\d+)\.\s+(.*)$")
BLOCKQUOTE_RE = re.compile(r"^>\s?(.*)$")
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")
SINGLE_COL_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*\|?\s*$")


def set_run_font(
    run,
    font_name: str,
    size_pt: float,
    color: Optional[RGBColor] = None,
    bold: Optional[bool] = None,
    italic: Optional[bool] = None,
    shading_hex: Optional[str] = None,
) -> None:
    """Apply consistent font metrics across all OOXML script slots."""
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    if color is not None:
        run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic

    r_pr = run._r.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), font_name)

    sz_val = str(int(round(size_pt * 2)))
    for tag in ("w:sz", "w:szCs"):
        el = r_pr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            r_pr.append(el)
        el.set(qn("w:val"), sz_val)

    if shading_hex:
        old = r_pr.find(qn("w:shd"))
        if old is not None:
            r_pr.remove(old)
        shd = parse_xml(
            f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{shading_hex}"/>'
        )
        r_pr.append(shd)


def set_paragraph_shading_and_border(
    paragraph,
    fill_hex: Optional[str] = None,
    top: Optional[Tuple[str, int, int]] = None,
    bottom: Optional[Tuple[str, int, int]] = None,
    left: Optional[Tuple[str, int, int]] = None,
    right: Optional[Tuple[str, int, int]] = None,
) -> None:
    """Set paragraph background fill and borders as (hex_color, sz_eighths_pt, space_pt)."""
    p_pr = paragraph._p.get_or_add_pPr()
    if fill_hex:
        old_shd = p_pr.find(qn("w:shd"))
        if old_shd is not None:
            p_pr.remove(old_shd)
        p_pr.append(
            parse_xml(
                f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>'
            )
        )

    sides = {"top": top, "bottom": bottom, "left": left, "right": right}
    if any(v is not None for v in sides.values()):
        old_bdr = p_pr.find(qn("w:pBdr"))
        if old_bdr is not None:
            p_pr.remove(old_bdr)
        parts = []
        for side, spec in sides.items():
            if spec is not None:
                color, sz, space = spec
                parts.append(
                    f'<w:{side} w:val="single" w:sz="{sz}" w:space="{space}" w:color="{color}"/>'
                )
        p_pr.append(parse_xml(f'<w:pBdr {nsdecls("w")}>{"".join(parts)}</w:pBdr>'))


def add_hyperlink(paragraph, text: str, url: str, size_pt: float) -> None:
    """Insert a genuine OOXML hyperlink (works in Word and Google Docs)."""
    part = paragraph.part
    r_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    r_fonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), BASE_FONT)
    r_pr.append(r_fonts)

    color_el = OxmlElement("w:color")
    color_el.set(qn("w:val"), "0563C1")
    r_pr.append(color_el)

    u_el = OxmlElement("w:u")
    u_el.set(qn("w:val"), "single")
    r_pr.append(u_el)

    sz_val = str(int(round(size_pt * 2)))
    for tag in ("w:sz", "w:szCs"):
        el = OxmlElement(tag)
        el.set(qn("w:val"), sz_val)
        r_pr.append(el)

    new_run.append(r_pr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def add_inline_runs(
    paragraph,
    text: str,
    base_size_pt: float = BODY_SIZE_PT,
    base_color: RGBColor = COLOR_TEXT,
    bold: bool = False,
    italic: bool = False,
) -> None:
    """Recursively render inline Markdown (bold, italic, inline code, links, <br>)."""
    br_parts = re.split(r"<br\s*/?>", text, flags=re.IGNORECASE)
    for b_idx, part in enumerate(br_parts):
        if b_idx > 0:
            paragraph.add_run().add_break()

        pos = 0
        for match in INLINE_PATTERN.finditer(part):
            if match.start() > pos:
                raw = part[pos : match.start()]
                run = paragraph.add_run(raw)
                set_run_font(run, BASE_FONT, base_size_pt, base_color, bold, italic)

            if match.group("code"):
                code_txt = match.group("code")[1:-1]
                run = paragraph.add_run(code_txt)
                set_run_font(
                    run,
                    CODE_FONT,
                    max(base_size_pt - 1.0, 8.5),
                    COLOR_CODE,
                    bold=bold,
                    italic=italic,
                    shading_hex="EFEFEF",
                )
            elif match.group("link"):
                link_label = match.group("link_text").strip()
                if link_label.startswith("`") and link_label.endswith("`") and len(link_label) >= 2:
                    link_label = link_label[1:-1]
                add_hyperlink(
                    paragraph,
                    link_label,
                    match.group("link_url").strip(),
                    base_size_pt,
                )
            elif match.group("bold_italic"):
                inner = match.group("bold_italic")[3:-3]
                add_inline_runs(
                    paragraph, inner, base_size_pt, base_color, bold=True, italic=True
                )
            elif match.group("bold"):
                inner = match.group("bold")[2:-2]
                add_inline_runs(
                    paragraph, inner, base_size_pt, base_color, bold=True, italic=italic
                )
            elif match.group("italic_star"):
                inner = match.group("italic_star")[1:-1]
                add_inline_runs(
                    paragraph, inner, base_size_pt, base_color, bold=bold, italic=True
                )
            elif match.group("italic_under"):
                inner = match.group("italic_under")[1:-1]
                add_inline_runs(
                    paragraph, inner, base_size_pt, base_color, bold=bold, italic=True
                )

            pos = match.end()

        if pos < len(part):
            tail = part[pos:]
            run = paragraph.add_run(tail)
            set_run_font(run, BASE_FONT, base_size_pt, base_color, bold, italic)


def cm_to_dxa(cm_val: float) -> int:
    return int(round(cm_val * 566.9291339))


def split_md_row(line: str) -> List[str]:
    """Split a Markdown table row respecting escaped pipes `\\|`."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped[:-1]
    cells = re.split(r"(?<!\\)\|", stripped)
    return [c.replace(r"\|", "|").strip() for c in cells]


def is_table_separator(line: str, expected_cols: int) -> bool:
    if expected_cols == 1:
        return bool(SINGLE_COL_SEP_RE.match(line))
    return bool(TABLE_SEP_RE.match(line)) and len(split_md_row(line)) == expected_cols


def compute_column_widths_cm(rows: Sequence[Sequence[str]], total_cm: float) -> List[float]:
    """Compute balanced column widths summing exactly to total_cm."""
    n_cols = len(rows[0])
    if n_cols == 1:
        return [total_cm]

    # Measure stripped text lengths (prefer 75th percentile-like weight so long outliers don't starve neighbors)
    plain = lambda s: re.sub(r"[`*_]", "", s).strip()
    weights: List[float] = []
    for c in range(n_cols):
        lengths = [max(len(plain(r[c])) if c < len(r) else 1, 1) for r in rows]
        header_len = lengths[0]
        body_max = max(lengths[1:], default=header_len)
        body_avg = sum(lengths[1:]) / len(lengths[1:]) if len(lengths) > 1 else header_len
        score = max(header_len * 1.15, body_avg * 0.85 + body_max * 0.25)
        weights.append(max(score, 4.0) ** 0.72)

    total_w = sum(weights)
    widths = [total_cm * w / total_w for w in weights]

    # Enforce sensible minimum width based on header word length so headers never wrap mid-word
    for i in range(n_cols):
        hdr_word_max = max((len(w) for w in plain(rows[0][i]).split()), default=2)
        min_w = min(max(1.75, hdr_word_max * 0.195 + 0.35), total_cm / n_cols)
        if widths[i] < min_w:
            widths[i] = min_w

    # Normalize back to exact total_cm
    scale = total_cm / sum(widths)
    widths = [w * scale for w in widths]
    return widths


def set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    old = tc_pr.find(qn("w:shd"))
    if old is not None:
        tc_pr.remove(old)
    tc_pr.append(
        parse_xml(
            f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>'
        )
    )


def set_cell_margins(cell, top: int = 80, bottom: int = 80, left: int = 110, right: int = 110) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    old = tc_pr.find(qn("w:tcMar"))
    if old is not None:
        tc_pr.remove(old)
    tc_mar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'  <w:top w:w="{top}" w:type="dxa"/>'
        f'  <w:left w:w="{left}" w:type="dxa"/>'
        f'  <w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'  <w:right w:w="{right}" w:type="dxa"/>'
        f"</w:tcMar>"
    )
    tc_pr.append(tc_mar)


def set_cell_width(cell, width_cm: float) -> None:
    dxa = cm_to_dxa(width_cm)
    tc_pr = cell._tc.get_or_add_tcPr()
    old = tc_pr.find(qn("w:tcW"))
    if old is not None:
        tc_pr.remove(old)
    tc_pr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{dxa}" w:type="dxa"/>'))


def set_table_borders_and_layout(table, widths_cm: Sequence[float]) -> None:
    tbl_pr = table._tbl.tblPr
    total_dxa = sum(cm_to_dxa(w) for w in widths_cm)

    for tag in ("w:tblW", "w:tblBorders", "w:tblLayout", "w:tblCellMar"):
        old = tbl_pr.find(qn(tag))
        if old is not None:
            tbl_pr.remove(old)

    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tbl_pr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="{TABLE_BORDER_COLOR}"/>'
            f'  <w:left w:val="single" w:sz="4" w:space="0" w:color="{TABLE_BORDER_COLOR}"/>'
            f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="{TABLE_BORDER_COLOR}"/>'
            f'  <w:right w:val="single" w:sz="4" w:space="0" w:color="{TABLE_BORDER_COLOR}"/>'
            f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{TABLE_BORDER_COLOR}"/>'
            f'  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{TABLE_BORDER_COLOR}"/>'
            f"</w:tblBorders>"
        )
    )

    # Rebuild tblGrid explicitly for Google Docs column fidelity
    old_grid = table._tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        table._tbl.remove(old_grid)
    grid = OxmlElement("w:tblGrid")
    for w in widths_cm:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(cm_to_dxa(w)))
        grid.append(col)
    tbl_pr.addnext(grid)


def set_row_flag(row, tag: str) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn(tag)) is None:
        tr_pr.append(OxmlElement(tag))


def parse_alignments(sep_line: str) -> List[WD_ALIGN_PARAGRAPH]:
    aligns: List[WD_ALIGN_PARAGRAPH] = []
    for raw in split_md_row(sep_line):
        s = raw.strip()
        if s.startswith(":") and s.endswith(":"):
            aligns.append(WD_ALIGN_PARAGRAPH.CENTER)
        elif s.endswith(":"):
            aligns.append(WD_ALIGN_PARAGRAPH.RIGHT)
        else:
            aligns.append(WD_ALIGN_PARAGRAPH.LEFT)
    return aligns


def add_markdown_table(
    doc: Document, header: List[str], sep_line: str, body_rows: List[List[str]]
) -> None:
    n_cols = len(header)
    all_rows = [header] + [
        (r + [""] * (n_cols - len(r)))[:n_cols] for r in body_rows
    ]
    widths_cm = compute_column_widths_cm(all_rows, CONTENT_WIDTH_CM)
    aligns = parse_alignments(sep_line)
    while len(aligns) < n_cols:
        aligns.append(WD_ALIGN_PARAGRAPH.LEFT)

    table = doc.add_table(rows=len(all_rows), cols=n_cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders_and_layout(table, widths_cm)

    for r_idx, row_data in enumerate(all_rows):
        row = table.rows[r_idx]
        is_header = r_idx == 0
        set_row_flag(row, "w:cantSplit")
        if is_header:
            set_row_flag(row, "w:tblHeader")

        for c_idx, cell_text in enumerate(row_data):
            cell = row.cells[c_idx]
            set_cell_width(cell, widths_cm[c_idx])
            set_cell_margins(cell, top=80, bottom=80, left=105, right=105)
            cell.vertical_alignment = (
                WD_ALIGN_VERTICAL.CENTER if is_header else WD_ALIGN_VERTICAL.TOP
            )
            if is_header:
                set_cell_shading(cell, HEADER_FILL)
            elif r_idx % 2 == 0:
                set_cell_shading(cell, ALT_ROW_FILL)

            p = cell.paragraphs[0]
            p.alignment = aligns[c_idx]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            add_inline_runs(
                p,
                cell_text,
                base_size_pt=TABLE_FONT_PT,
                base_color=COLOR_H1 if is_header else COLOR_TEXT,
                bold=is_header,
            )

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(6)


def add_code_block(doc: Document, code_lines: List[str], lang: str = "") -> None:
    """Render code block as shaded Consolas 9.5 pt paragraphs (does not inflate doc.tables count)."""
    if not code_lines:
        return

    # Subtle language label above code block when specified (except blank)
    if lang:
        lbl = doc.add_paragraph()
        lbl.paragraph_format.space_before = Pt(5)
        lbl.paragraph_format.space_after = Pt(1)
        lbl.paragraph_format.keep_with_next = True
        r_lbl = lbl.add_run(lang.upper())
        set_run_font(r_lbl, CODE_FONT, 7.5, COLOR_MUTED, bold=True)

    # Emit lines inside one shaded bordered paragraph block using consecutive
    # identical pBdr+shd so Word & Google Docs merge them into a single clean box
    # (and blank lines stay inside the same shaded container).
    total = len(code_lines)
    border_spec = (CODE_BORDER_COLOR, 4, 6)
    for idx, line in enumerate(code_lines):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Cm(0.25)
        pf.right_indent = Cm(0.25)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0 if idx < total - 1 else 6)
        pf.line_spacing = 1.12
        if idx < total - 1 and total <= 14:
            pf.keep_with_next = True
        set_paragraph_shading_and_border(
            p,
            fill_hex=CODE_BG_FILL,
            top=border_spec,
            bottom=border_spec,
            left=border_spec,
            right=border_spec,
        )
        # Keep empty lines visibly tall inside the shaded block
        text = line if line != "" else " "
        run = p.add_run(text)
        set_run_font(run, CODE_FONT, CODE_SIZE_PT, COLOR_CODE)


def add_heading_paragraph(doc: Document, level: int, text: str) -> None:
    """Create H1-H4 styled paragraph compatible with Word Outline & Google Docs TOC."""
    style_name = f"Heading {level}"
    p = doc.add_paragraph(style=style_name)
    pf = p.paragraph_format
    pf.keep_with_next = True

    specs = {
        1: (16.5, COLOR_H1, 14, 6, True),
        2: (13.5, COLOR_H2, 14, 5, True),
        3: (11.5, COLOR_H3, 10, 4, False),
        4: (11.0, COLOR_H4, 8, 3, False),
    }
    size_pt, color, sb, sa, has_rule = specs[level]
    pf.space_before = Pt(sb)
    pf.space_after = Pt(sa)
    pf.line_spacing = 1.15

    if has_rule:
        set_paragraph_shading_and_border(
            p, bottom=("2F5496" if level == 1 else "B4C6E7", 8 if level == 1 else 4, 3)
        )

    add_inline_runs(p, text, base_size_pt=size_pt, base_color=color, bold=True)


def add_blockquote(doc: Document, lines: List[str]) -> None:
    """Render Markdown blockquote lines as a styled left-bordered callout paragraph."""
    if not lines:
        return
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.55)
    pf.right_indent = Cm(0.35)
    pf.space_before = Pt(3)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.15
    set_paragraph_shading_and_border(
        p,
        fill_hex=ALT_ROW_FILL,
        left=("2F5496", 18, 8),
    )
    for idx, bq_line in enumerate(lines):
        if idx > 0:
            p.add_run().add_break()
        add_inline_runs(p, bq_line, base_size_pt=10.0, base_color=COLOR_MUTED)


def add_horizontal_rule(doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    set_paragraph_shading_and_border(p, bottom=(HR_COLOR, 6, 1))


def add_list_item(
    doc: Document, marker: str, text: str, level: int = 0, space_after_pt: float = 3.0
) -> None:
    p = doc.add_paragraph()
    pf = p.paragraph_format
    base_indent_cm = 0.75 + level * 0.65
    pf.left_indent = Cm(base_indent_cm)
    pf.first_line_indent = Cm(-0.48)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after_pt)
    pf.line_spacing = 1.15

    m_run = p.add_run(marker)
    marker_color = COLOR_H2 if marker in ("☐ ", "☑ ") else COLOR_TEXT
    set_run_font(m_run, BASE_FONT, BODY_SIZE_PT, marker_color, bold=marker.rstrip(".").isdigit())
    add_inline_runs(p, text, base_size_pt=BODY_SIZE_PT, base_color=COLOR_TEXT)


def add_image_block(doc: Document, alt: str, raw_path: str, base_dir: Path) -> None:
    img_path = Path(raw_path.strip())
    if not img_path.is_absolute():
        img_path = (base_dir / img_path).resolve()

    if not img_path.exists():
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(f"[Изображение не найдено: {raw_path}]")
        set_run_font(r, BASE_FONT, 10.0, COLOR_MUTED, italic=True)
        return

    width_cm = CONTENT_WIDTH_CM
    if Image is not None:
        with Image.open(img_path) as im:
            w_px, h_px = im.size
            dpi = im.info.get("dpi", (96, 96))[0] or 96
            natural_cm = w_px / dpi * 2.54
            width_cm = min(natural_cm, CONTENT_WIDTH_CM)
            if width_cm < 4.0 and natural_cm >= 4.0:
                width_cm = 4.0

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2 if alt else 6)
    p.paragraph_format.keep_with_next = bool(alt)
    p.add_run().add_picture(str(img_path), width=Cm(width_cm))

    if alt:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_before = Pt(0)
        cap.paragraph_format.space_after = Pt(6)
        r = cap.add_run(alt)
        set_run_font(r, BASE_FONT, CAPTION_FONT_PT, COLOR_MUTED, italic=True)


def configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(PAGE_WIDTH_CM)
    section.page_height = Cm(PAGE_HEIGHT_CM)
    section.top_margin = Cm(MARGIN_CM)
    section.bottom_margin = Cm(MARGIN_CM)
    section.left_margin = Cm(MARGIN_CM)
    section.right_margin = Cm(MARGIN_CM)

    normal = doc.styles["Normal"]
    normal.font.name = BASE_FONT
    normal.font.size = Pt(BODY_SIZE_PT)
    normal.font.color.rgb = COLOR_TEXT
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(4)

    r_pr = normal.element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), BASE_FONT)

    # Align Heading styles with Calibri font family (so outline & Google Docs stay cohesive)
    for lvl, (sz, col) in {
        1: (16.5, COLOR_H1),
        2: (13.5, COLOR_H2),
        3: (11.5, COLOR_H3),
        4: (11.0, COLOR_H4),
    }.items():
        st = doc.styles[f"Heading {lvl}"]
        st.font.name = BASE_FONT
        st.font.size = Pt(sz)
        st.font.bold = True
        st.font.color.rgb = col


def convert_markdown_to_docx(input_path: Path, output_path: Path) -> None:
    raw_text = input_path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()
    base_dir = input_path.parent

    doc = Document()
    configure_document(doc)

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        # Skip blank lines
        if not line.strip():
            i += 1
            continue

        # 1. Fenced code block
        fence_m = FENCE_RE.match(line.strip())
        if fence_m:
            lang = fence_m.group(1) or ""
            code_lines: List[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1  # consume closing fence
            add_code_block(doc, code_lines, lang)
            continue

        # 2. Horizontal rule
        if HR_RE.match(line):
            add_horizontal_rule(doc)
            i += 1
            continue

        # 3. Heading H1-H4
        head_m = HEADING_RE.match(line)
        if head_m:
            level = len(head_m.group(1))
            add_heading_paragraph(doc, level, head_m.group(2).strip())
            i += 1
            continue

        # 4. Standalone image
        img_m = IMAGE_RE.match(line.strip())
        if img_m:
            add_image_block(doc, img_m.group(1), img_m.group(2), base_dir)
            i += 1
            continue

        # 4b. Blockquote (> ...)
        bq_m = BLOCKQUOTE_RE.match(line.strip())
        if bq_m:
            bq_lines: List[str] = [bq_m.group(1).strip()]
            i += 1
            while i < n:
                nxt_bq = BLOCKQUOTE_RE.match(lines[i].strip())
                if not nxt_bq:
                    break
                bq_lines.append(nxt_bq.group(1).strip())
                i += 1
            add_blockquote(doc, bq_lines)
            continue

        # 5. Markdown table
        if "|" in line and i + 1 < n:
            header_cells = split_md_row(line)
            if len(header_cells) >= 1 and is_table_separator(lines[i + 1], len(header_cells)):
                sep_line = lines[i + 1]
                body_rows: List[List[str]] = []
                i += 2
                while i < n and lines[i].strip() and "|" in lines[i]:
                    body_rows.append(split_md_row(lines[i]))
                    i += 1
                add_markdown_table(doc, header_cells, sep_line, body_rows)
                continue

        # 6. Checkbox list item
        chk_m = CHECKBOX_RE.match(line)
        if chk_m:
            indent_level = len(chk_m.group(1)) // 2
            checked = chk_m.group(2).lower() == "x"
            marker = "☑ " if checked else "☐ "
            add_list_item(doc, marker, chk_m.group(3).strip(), level=indent_level)
            i += 1
            continue

        # 7. Bullet list item
        bul_m = BULLET_RE.match(line)
        if bul_m:
            indent_level = len(bul_m.group(1)) // 2
            add_list_item(doc, "• ", bul_m.group(2).strip(), level=indent_level)
            i += 1
            continue

        # 8. Ordered list item (with optional indented continuation lines, e.g., US-01..US-03)
        ord_m = ORDERED_RE.match(line)
        if ord_m:
            indent_level = len(ord_m.group(1)) // 2
            marker = f"{ord_m.group(2)}. "
            item_text = ord_m.group(3).strip()
            # Collect continuation lines indented by >= 2 spaces that aren't a new list item
            cont_lines: List[str] = []
            i += 1
            while i < n and lines[i].startswith(("  ", "\t")):
                nxt = lines[i]
                if (
                    CHECKBOX_RE.match(nxt)
                    or BULLET_RE.match(nxt)
                    or ORDERED_RE.match(nxt)
                    or FENCE_RE.match(nxt.strip())
                ):
                    break
                cont_lines.append(nxt.strip())
                i += 1
            if cont_lines:
                add_list_item(doc, marker, item_text, level=indent_level, space_after_pt=1.0)
                for c_idx, c_line in enumerate(cont_lines):
                    cp = doc.add_paragraph()
                    cp.paragraph_format.left_indent = Cm(0.75 + indent_level * 0.65)
                    cp.paragraph_format.space_before = Pt(0)
                    cp.paragraph_format.space_after = Pt(
                        4.0 if c_idx == len(cont_lines) - 1 else 1.5
                    )
                    cp.paragraph_format.line_spacing = 1.15
                    add_inline_runs(cp, c_line, base_size_pt=BODY_SIZE_PT, base_color=COLOR_TEXT)
            else:
                add_list_item(doc, marker, item_text, level=indent_level)
            continue

        # 9. Regular paragraph (group consecutive non-special lines cleanly with line breaks)
        para_lines = [line.strip()]
        i += 1
        while i < n:
            nxt = lines[i]
            if (
                not nxt.strip()
                or HEADING_RE.match(nxt)
                or FENCE_RE.match(nxt.strip())
                or HR_RE.match(nxt)
                or IMAGE_RE.match(nxt.strip())
                or BLOCKQUOTE_RE.match(nxt.strip())
                or CHECKBOX_RE.match(nxt)
                or BULLET_RE.match(nxt)
                or ORDERED_RE.match(nxt)
            ):
                break
            if "|" in nxt and i + 1 < n and is_table_separator(lines[i + 1], len(split_md_row(nxt))):
                break
            para_lines.append(nxt.strip())
            i += 1

        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.15
        for idx, pl in enumerate(para_lines):
            if idx > 0:
                p.add_run().add_break()
            add_inline_runs(p, pl, base_size_pt=BODY_SIZE_PT, base_color=COLOR_TEXT)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert a Markdown QA lab draft into a formatted .docx document."
    )
    parser.add_argument("--input", required=True, help="Path to source Markdown (.md) file")
    parser.add_argument("--output", required=True, help="Path to target Word (.docx) file")
    args = parser.parse_args()

    input_path = Path(args.input).resolve()
    output_path = Path(args.output).resolve()
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    convert_markdown_to_docx(input_path, output_path)
    print(f"Generated: {output_path} ({output_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
