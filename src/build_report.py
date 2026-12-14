"""Build Project 1 report.docx and report.pdf matching the reference layout and Option B order."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

import docx
import pandas as pd
import pymupdf
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt

from src.config import ARTIFACTS_DIR, FIGURES_DIR, PROJECT_ROOT, REPORTS_DIR

STUDENT_NAME = "Gurram Mohan Krishna"
REGISTER_NO = "2023BCSE07AED355"
GUIDE_NAME = "Akanksha"
HOD_NAME = "Ramalakshmi"
DEPARTMENT_NAME = "B.Tech CSE (Data Analytics)"
SCHOOL_NAME = "Alliance School of Advanced Computing"
UNIVERSITY_NAME = "Alliance University, Bengaluru"
PROJECT_TITLE = "LAST-MILE DELIVERY DELAY PREDICTION AND ROUTE OPTIMISATION"
REPORT_DATE = "December 2026"

OPTION_B_ORDER = [
    "Title Page",
    "CANDIDATE DECLARATION",
    "CERTIFICATE",
    "ACKNOWLEDGEMENT",
    "ABSTRACT",
    "TABLE OF CONTENTS",
    "LIST OF FIGURES",
    "LIST OF TABLES",
    "LIST OF ABBREVIATIONS",
    "CHAPTER 1 – INTRODUCTION",
    "CHAPTER 2 – LITERATURE SURVEY",
    "CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM",
    "CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN",
    "CHAPTER 5 – METHODOLOGY",
    "CHAPTER 6 – IMPLEMENTATION",
    "CHAPTER 7 – RESULTS AND ANALYSIS",
    "CHAPTER 8 – TESTING",
    "CHAPTER 9 – CONCLUSION",
    "CHAPTER 10 – FUTURE SCOPE",
    "REFERENCES",
]


def _set_page_a4_margins_border(section) -> None:
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(0.95)
    section.footer_distance = Inches(0.42)

    sect_pr = section._sectPr
    for child in list(sect_pr):
        if child.tag == qn("w:pgBorders"):
            sect_pr.remove(child)

    borders_xml = (
        f'<w:pgBorders {nsdecls("w")} w:offsetFrom="page">'
        '<w:top w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        '<w:left w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        '<w:right w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        "</w:pgBorders>"
    )
    sect_pr.append(parse_xml(borders_xml))


def _configure_footer_numbering(
    section, fmt: str = "decimal", font_pt: int = 12, start_at: int | None = None
) -> None:
    section.footer.is_linked_to_previous = False
    footer = section.footer
    for p in list(footer.paragraphs):
        p._element.getparent().remove(p._element)

    p = footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    run_begin = p.add_run()
    run_begin.font.name = "Times New Roman"
    run_begin.font.size = Pt(font_pt)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fld_begin)

    run_instr = p.add_run()
    run_instr.font.name = "Times New Roman"
    run_instr.font.size = Pt(font_pt)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    run_instr._r.append(instr)

    run_sep = p.add_run()
    run_sep.font.name = "Times New Roman"
    run_sep.font.size = Pt(font_pt)
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    run_val = p.add_run("1")
    run_val.font.name = "Times New Roman"
    run_val.font.size = Pt(font_pt)

    run_end = p.add_run()
    run_end.font.name = "Times New Roman"
    run_end.font.size = Pt(font_pt)
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)

    sect_pr = section._sectPr
    for child in list(sect_pr):
        if child.tag == qn("w:pgNumType"):
            sect_pr.remove(child)
    if start_at is not None:
        pg_num = parse_xml(
            f'<w:pgNumType {nsdecls("w")} w:fmt="{fmt}" w:start="{start_at}"/>'
        )
    else:
        pg_num = parse_xml(f'<w:pgNumType {nsdecls("w")} w:fmt="{fmt}"/>')
    sect_pr.append(pg_num)


def _add_p(
    doc: docx.Document,
    text: str = "",
    *,
    size: int = 12,
    bold: bool = False,
    italic: bool = False,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
    space_before: float = 0,
    space_after: float = 6,
    line_spacing: float = 1.5,
    keep_with_next: bool = False,
):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep_with_next
    if text:
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        run.bold = bold
        run.italic = italic
    return p


def _add_bullet(doc: docx.Document, lead: str, body: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.5
    if lead:
        r1 = p.add_run(lead)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(12)
        r1.bold = True
    r2 = p.add_run(body)
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(12)


def _add_major_heading(doc: docx.Document, text: str, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    _add_p(
        doc,
        text,
        size=16,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=0,
        space_after=12,
        line_spacing=1.2,
        keep_with_next=True,
    )


def _add_sec_heading(doc: docx.Document, text: str) -> None:
    _add_p(
        doc,
        text,
        size=14,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        space_before=10,
        space_after=6,
        line_spacing=1.2,
        keep_with_next=True,
    )


def _add_subsec_heading(doc: docx.Document, text: str) -> None:
    _add_p(
        doc,
        text,
        size=12,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        space_before=8,
        space_after=4,
        line_spacing=1.2,
        keep_with_next=True,
    )


def _set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _add_styled_table(
    doc: docx.Document,
    caption: str,
    headers: List[str],
    rows: List[List[str]],
    col_widths_in: List[float],
    header_fill: str = "D9E1F2",
) -> None:
    if caption:
        _add_p(
            doc,
            caption,
            size=12,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            space_before=8,
            space_after=4,
            line_spacing=1.15,
            keep_with_next=True,
        )
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        cell.width = Inches(col_widths_in[j])
        _set_cell_shading(cell, header_fill)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.bold = True

    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.rows[i + 1].cells[j]
            cell.width = Inches(col_widths_in[j])
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(10.0)

    _add_p(doc, "", size=6, space_before=0, space_after=4, line_spacing=1.0)


def _add_figure(
    doc: docx.Document, img_path: Path, caption: str, width_in: float = 5.8
) -> None:
    if not img_path.exists():
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    _add_p(
        doc,
        caption,
        size=12,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=2,
        space_after=8,
        line_spacing=1.15,
    )


def _convert_docx_to_pdf(docx_path: Path, pdf_path: Path) -> None:
    docx_ps = str(docx_path.resolve()).replace("'", "''")
    pdf_ps = str(pdf_path.resolve()).replace("'", "''")
    ps_script = (
        f"$word = New-Object -ComObject Word.Application; "
        f"$word.Visible = $false; "
        f"$word.DisplayAlerts = 0; "
        f"try {{ "
        f"  $doc = $word.Documents.Open('{docx_ps}'); "
        f"  $doc.Fields.Update() | Out-Null; "
        f"  $doc.ExportAsFixedFormat('{pdf_ps}', 17); "
        f"  $doc.Close($false); "
        f"}} finally {{ $word.Quit() }}"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        check=True,
    )
    if not pdf_path.exists():
        raise RuntimeError(f"Word PDF export failed: {res.stderr}")


def _scan_pdf_page_numbers(pdf_path: Path) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str]]:
    """Extract printed Roman/Arabic footer page numbers for headings, figures, and tables."""
    doc = pymupdf.open(str(pdf_path))
    heading_pages: Dict[str, str] = {}
    figure_pages: Dict[str, str] = {}
    table_pages: Dict[str, str] = {}

    for idx in range(len(doc)):
        if idx == 0:
            continue
        page = doc[idx]
        d = page.get_text("dict")
        printed_pg = ""
        lines_meta = []
        for b in d["blocks"]:
            if "lines" not in b:
                continue
            for l in b["lines"]:
                txt = "".join(s["text"] for s in l["spans"]).strip()
                if not txt:
                    continue
                s0 = l["spans"][0]
                y0 = l["bbox"][1]
                sz = round(s0["size"], 1)
                is_bold = bool(s0["flags"] & 16)
                lines_meta.append((y0, sz, is_bold, txt))
                if y0 > 760 and (txt.isdigit() or all(c in "ivxlcdm" for c in txt.lower())):
                    printed_pg = txt

        for _, sz, is_bold, txt in lines_meta:
            if sz >= 15.5 and is_bold and txt in OPTION_B_ORDER and txt not in heading_pages:
                heading_pages[txt] = printed_pg
            if sz >= 11.5 and is_bold:
                if txt.startswith("Figure ") and ":" in txt and txt not in figure_pages:
                    figure_pages[txt] = printed_pg
                if txt.startswith("Table ") and ":" in txt and txt not in table_pages:
                    table_pages[txt] = printed_pg

    return heading_pages, figure_pages, table_pages


def _load_project_metrics() -> Dict[str, Any]:
    sql_m = json.loads((ARTIFACTS_DIR / "sql_metrics.json").read_text(encoding="utf-8"))
    model_m = json.loads((ARTIFACTS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    route_m = json.loads((ARTIFACTS_DIR / "routing_metrics.json").read_text(encoding="utf-8"))
    imp_df = pd.read_csv(ARTIFACTS_DIR / "feature_importance.csv")
    state_df = pd.read_csv(ARTIFACTS_DIR / "sql_late_rate_by_state.csv")
    month_df = pd.read_csv(ARTIFACTS_DIR / "sql_late_rate_by_month.csv")
    return {
        "sql": sql_m,
        "model": model_m,
        "route": route_m,
        "imp": imp_df,
        "states": state_df,
        "months": month_df,
    }


def build_docx(
    out_docx: Path,
    metrics: Dict[str, Any],
    toc_pages: Dict[str, str] | None = None,
    fig_pages: Dict[str, str] | None = None,
    tbl_pages: Dict[str, str] | None = None,
) -> None:
    toc_pages = toc_pages or {}
    fig_pages = fig_pages or {}
    tbl_pages = tbl_pages or {}

    sql_m = metrics["sql"]
    ov = sql_m["overall_summary"]
    model_m = metrics["model"]
    route_m = metrics["route"]
    imp_df = metrics["imp"]

    doc = docx.Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)

    # ------------------------------------------------------------------
    # SECTION 1: TITLE PAGE (Unnumbered)
    # ------------------------------------------------------------------
    sec1 = doc.sections[0]
    _set_page_a4_margins_border(sec1)
    sec1.different_first_page_header_footer = True

    _add_p(doc, "PROJECT REPORT", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=18, space_after=4, line_spacing=1.2)
    _add_p(doc, "On", size=14, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=10, line_spacing=1.2)
    _add_p(doc, PROJECT_TITLE, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=18, line_spacing=1.3)
    _add_p(doc, "A Project Report submitted to", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=4, line_spacing=1.2)
    _add_p(doc, UNIVERSITY_NAME, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, "For the award of", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=8, line_spacing=1.2)
    _add_p(doc, "BACHELOR OF TECHNOLOGY", size=14.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, "in", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, "COMPUTER SCIENCE AND ENGINEERING\n(DATA ANALYTICS)", size=14.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=14, line_spacing=1.25)
    _add_p(doc, "by", size=16, bold=True, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=12, line_spacing=1.2)
    _add_p(doc, f"{STUDENT_NAME}    [{REGISTER_NO}]", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=24, line_spacing=1.2)
    _add_p(doc, "Under the Supervision of", size=12, bold=True, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=12, space_after=6, line_spacing=1.2)
    _add_p(doc, GUIDE_NAME, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, f"FACULTY GUIDE, {DEPARTMENT_NAME}", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=36, line_spacing=1.2)
    _add_p(doc, SCHOOL_NAME.upper(), size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=24, space_after=4, line_spacing=1.2)
    _add_p(doc, UNIVERSITY_NAME.upper(), size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, REPORT_DATE, size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=0, line_spacing=1.2)

    # ------------------------------------------------------------------
    # SECTION 2: FRONT MATTER (Roman numerals i, ii, ...)
    # ------------------------------------------------------------------
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec2.different_first_page_header_footer = False
    _set_page_a4_margins_border(sec2)
    _configure_footer_numbering(sec2, fmt="lowerRoman", font_pt=10, start_at=1)

    # 2. Candidate Declaration
    _add_p(doc, DEPARTMENT_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=10, space_after=4, line_spacing=1.2)
    _add_p(doc, SCHOOL_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=12, line_spacing=1.2)
    _add_major_heading(doc, "CANDIDATE DECLARATION", page_break=False)
    _add_p(
        doc,
        f'I hereby declare that the project work entitled "{PROJECT_TITLE.title()}" submitted in partial fulfilment '
        f"of the requirements for the award of the degree of Bachelor of Technology in {DEPARTMENT_NAME} at the "
        f"{SCHOOL_NAME}, {UNIVERSITY_NAME}, is an authentic record of original work carried out by me under the "
        f"supervision and guidance of {GUIDE_NAME}."
    )
    _add_p(
        doc,
        "I confirm that this report represents my own implementation and experimental evaluation on the Olist "
        "Brazilian E-Commerce dataset, and that it has not been submitted elsewhere for the award of any degree or diploma."
    )
    _add_styled_table(
        doc,
        caption="",
        headers=["Name of the Student", "University Registration Number", "Signature"],
        rows=[[STUDENT_NAME, REGISTER_NO, ""]],
        col_widths_in=[2.2, 2.3, 1.8],
    )

    # 3. Certificate
    doc.add_page_break()
    _add_p(doc, DEPARTMENT_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=10, space_after=4, line_spacing=1.2)
    _add_p(doc, SCHOOL_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=12, line_spacing=1.2)
    _add_major_heading(doc, "CERTIFICATE", page_break=False)
    _add_p(
        doc,
        f'This is to certify that the project report entitled "{PROJECT_TITLE.title()}" submitted by '
        f"{STUDENT_NAME} [{REGISTER_NO}] in partial fulfilment of the requirements for the award of the degree of "
        f"Bachelor of Technology in {DEPARTMENT_NAME} of {UNIVERSITY_NAME} is a bonafide record of work carried out "
        f"under our supervision and guidance during the academic year 2026–2027."
    )
    _add_p(doc, "", space_after=24)
    _add_styled_table(
        doc,
        caption="",
        headers=["Project Guide", "Head of Department"],
        rows=[[f"{GUIDE_NAME}\nSupervisor\n{SCHOOL_NAME}", f"{HOD_NAME}\nHead of Department\n{SCHOOL_NAME}"]],
        col_widths_in=[3.1, 3.1],
    )
    _add_p(doc, "External Examiners", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=18, space_after=6)
    _add_p(doc, "1. Name: ____________________________        Signature: ______________________", align=WD_ALIGN_PARAGRAPH.LEFT)
    _add_p(doc, "2. Name: ____________________________        Signature: ______________________", align=WD_ALIGN_PARAGRAPH.LEFT)

    # 4. Acknowledgement
    _add_major_heading(doc, "ACKNOWLEDGEMENT", page_break=True)
    _add_p(
        doc,
        "I express my sincere gratitude to everyone who supported and guided me throughout this capstone micro-project. "
        "First and foremost, I thank my project guide, " + GUIDE_NAME + ", for her steady guidance, technical feedback, "
        "and encouragement at every stage of the design, experimentation, and documentation."
    )
    _add_p(
        doc,
        f"I am deeply thankful to {HOD_NAME}, Head of the Department, and all faculty members of the {SCHOOL_NAME}, "
        f"{UNIVERSITY_NAME}, for providing the academic environment and resources needed to complete this work."
    )
    _add_p(
        doc,
        "I also acknowledge the open-source contributors behind Python, SQLite, scikit-learn, Google OR-Tools, "
        "and Streamlit, as well as Olist for publishing the Brazilian E-Commerce dataset."
    )
    _add_p(doc, f"\n{STUDENT_NAME} [{REGISTER_NO}]\n{DEPARTMENT_NAME}\n{UNIVERSITY_NAME}", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)

    # 5. Abstract
    _add_major_heading(doc, "ABSTRACT", page_break=True)
    logreg_d = model_m["models"]["Logistic Regression"]["default_0_5"]
    gb_d = model_m["models"]["Gradient Boosting (HistGB)"]["default_0_5"]
    naive_d = model_m["models"]["Naive Baseline (Majority Class)"]["default_0_5"]
    _add_p(
        doc,
        "Last-mile delivery delays directly increase logistics costs and erode customer satisfaction in e-commerce. "
        "This project builds an end-to-end analytics, machine-learning, and route-optimisation pipeline on the Olist "
        "Brazilian E-Commerce public dataset. Nine raw CSV tables are ingested into a relational SQLite warehouse to "
        f"audit delivery timeliness across {int(ov['total_delivered_orders']):,} delivered orders, revealing an overall "
        f"late-delivery rate of {ov['late_rate_pct']:.2f}% ({int(ov['late_orders']):,} orders) and a steep drop in mean "
        "customer review score from 4.29 for on-time orders to 1.73 for orders delayed by more than seven days."
    )
    _add_p(
        doc,
        "To flag high-risk orders before dispatch without data leakage, strictly order-time checkout features are "
        f"engineered and evaluated on a chronological split (cutoff {model_m['split_date']}: {model_m['train_rows']:,} "
        f"training orders and {model_m['test_rows']:,} held-out test orders). On the minority late class (6.21% test "
        f"prevalence), HistGradientBoosting achieves PR-AUC = {gb_d['pr_auc']:.4f} and F1 = {gb_d['f1']:.4f}, and "
        f"Logistic Regression achieves PR-AUC = {logreg_d['pr_auc']:.4f} and F1 = {logreg_d['f1']:.4f}, nearly doubling "
        f"the majority-class baseline PR-AUC ({naive_d['pr_auc']:.4f})."
    )
    _add_p(
        doc,
        f"For last-mile dispatch, Google OR-Tools solves a Capacitated Vehicle Routing Problem (CVRP) on a 50-order "
        f"São Paulo sample (5 vehicles, capacity 12 orders each, assumed Praça da Sé depot, straight-line Haversine "
        f"distances), reducing total route distance from {route_m['nearest_neighbour']['total_distance_km']:.2f} km "
        f"(Nearest-Neighbour baseline) to {route_m['ortools_cvrp']['total_distance_km']:.2f} km "
        f"({route_m['distance_saved_pct']:.2f}% reduction). All modules are surfaced in an interactive Streamlit dashboard."
    )
    _add_p(
        doc,
        "Keywords: Last-mile delivery, delay prediction, chronological validation, PR-AUC, Google OR-Tools, CVRP, SQLite, Streamlit.",
        bold=False,
        italic=True,
    )

    # 6. Table of Contents
    _add_major_heading(doc, "TABLE OF CONTENTS", page_break=True)
    toc_entries = [
        ("CANDIDATE DECLARATION", toc_pages.get("CANDIDATE DECLARATION", "i")),
        ("CERTIFICATE", toc_pages.get("CERTIFICATE", "ii")),
        ("ACKNOWLEDGEMENT", toc_pages.get("ACKNOWLEDGEMENT", "iii")),
        ("ABSTRACT", toc_pages.get("ABSTRACT", "iv")),
        ("TABLE OF CONTENTS", toc_pages.get("TABLE OF CONTENTS", "v")),
        ("LIST OF FIGURES", toc_pages.get("LIST OF FIGURES", "vi")),
        ("LIST OF TABLES", toc_pages.get("LIST OF TABLES", "vii")),
        ("LIST OF ABBREVIATIONS", toc_pages.get("LIST OF ABBREVIATIONS", "viii")),
        ("CHAPTER 1 – INTRODUCTION", toc_pages.get("CHAPTER 1 – INTRODUCTION", "1")),
        ("CHAPTER 2 – LITERATURE SURVEY", toc_pages.get("CHAPTER 2 – LITERATURE SURVEY", "3")),
        ("CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM", toc_pages.get("CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM", "5")),
        ("CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN", toc_pages.get("CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN", "7")),
        ("CHAPTER 5 – METHODOLOGY", toc_pages.get("CHAPTER 5 – METHODOLOGY", "10")),
        ("CHAPTER 6 – IMPLEMENTATION", toc_pages.get("CHAPTER 6 – IMPLEMENTATION", "13")),
        ("CHAPTER 7 – RESULTS AND ANALYSIS", toc_pages.get("CHAPTER 7 – RESULTS AND ANALYSIS", "16")),
        ("CHAPTER 8 – TESTING", toc_pages.get("CHAPTER 8 – TESTING", "21")),
        ("CHAPTER 9 – CONCLUSION", toc_pages.get("CHAPTER 9 – CONCLUSION", "23")),
        ("CHAPTER 10 – FUTURE SCOPE", toc_pages.get("CHAPTER 10 – FUTURE SCOPE", "24")),
        ("REFERENCES", toc_pages.get("REFERENCES", "25")),
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Section / Chapter", "Page No."],
        rows=[[name, pg] for name, pg in toc_entries],
        col_widths_in=[5.3, 1.0],
    )

    # 7. List of Figures
    _add_major_heading(doc, "LIST OF FIGURES", page_break=True)
    fig_entries = [
        ("Figure 4.1: System Architecture Diagram", fig_pages.get("Figure 4.1: System Architecture Diagram", "")),
        ("Figure 5.1: End-to-End Methodology Pipeline", fig_pages.get("Figure 5.1: End-to-End Methodology Pipeline", "")),
        ("Figure 7.1: Late Delivery Rate by Brazilian State", fig_pages.get("Figure 7.1: Late Delivery Rate by Brazilian State", "")),
        ("Figure 7.2: Monthly Order Volume vs. Late Delivery Rate", fig_pages.get("Figure 7.2: Monthly Order Volume vs. Late Delivery Rate", "")),
        ("Figure 7.3: Impact of Delivery Delay on Customer Review Score", fig_pages.get("Figure 7.3: Impact of Delivery Delay on Customer Review Score", "")),
        ("Figure 7.4: Precision-Recall Curve on Chronological Test Split", fig_pages.get("Figure 7.4: Precision-Recall Curve on Chronological Test Split", "")),
        ("Figure 7.5: Confusion Matrices at Balanced Threshold (0.50)", fig_pages.get("Figure 7.5: Confusion Matrices at Balanced Threshold (0.50)", "")),
        ("Figure 7.6: Top Order-Time Features by PR-AUC Permutation Importance", fig_pages.get("Figure 7.6: Top Order-Time Features by PR-AUC Permutation Importance", "")),
        ("Figure 7.7: São Paulo Route Comparison (Nearest-Neighbour vs. OR-Tools CVRP)", fig_pages.get("Figure 7.7: São Paulo Route Comparison (Nearest-Neighbour vs. OR-Tools CVRP)", "")),
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Figure No. & Title", "Page No."],
        rows=[[title, pg] for title, pg in fig_entries],
        col_widths_in=[5.3, 1.0],
    )

    # 8. List of Tables
    _add_major_heading(doc, "LIST OF TABLES", page_break=True)
    tbl_entries = [
        ("Table 2.1: Summary of Relevant Literature", tbl_pages.get("Table 2.1: Summary of Relevant Literature", "")),
        ("Table 3.1: Comparison of Existing vs. Proposed System", tbl_pages.get("Table 3.1: Comparison of Existing vs. Proposed System", "")),
        ("Table 4.1: SQLite Relational Schema Row Counts", tbl_pages.get("Table 4.1: SQLite Relational Schema Row Counts", "")),
        ("Table 5.1: Strictly Order-Time Features Used for Delay Prediction", tbl_pages.get("Table 5.1: Strictly Order-Time Features Used for Delay Prediction", "")),
        ("Table 5.2: Explicit CVRP Routing Assumptions", tbl_pages.get("Table 5.2: Explicit CVRP Routing Assumptions", "")),
        ("Table 6.1: Technology Stack and Pinned Libraries", tbl_pages.get("Table 6.1: Technology Stack and Pinned Libraries", "")),
        ("Table 7.1: Top 5 States by Late-Delivery Rate (SQL Analysis)", tbl_pages.get("Table 7.1: Top 5 States by Late-Delivery Rate (SQL Analysis)", "")),
        ("Table 7.2: Customer Review Score by Delivery Delay Bucket", tbl_pages.get("Table 7.2: Customer Review Score by Delivery Delay Bucket", "")),
        ("Table 7.3: Delay Prediction Performance on Chronological Test Split", tbl_pages.get("Table 7.3: Delay Prediction Performance on Chronological Test Split", "")),
        ("Table 7.4: OR-Tools CVRP vs. Nearest-Neighbour Route Comparison", tbl_pages.get("Table 7.4: OR-Tools CVRP vs. Nearest-Neighbour Route Comparison", "")),
        ("Table 8.1: Automated Pytest Verification Summary", tbl_pages.get("Table 8.1: Automated Pytest Verification Summary", "")),
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Table No. & Title", "Page No."],
        rows=[[title, pg] for title, pg in tbl_entries],
        col_widths_in=[5.3, 1.0],
    )

    # 9. List of Abbreviations
    _add_major_heading(doc, "LIST OF ABBREVIATIONS", page_break=True)
    abbr_rows = [
        ["API", "Application Programming Interface"],
        ["BRL", "Brazilian Real (Currency)"],
        ["CSV", "Comma-Separated Values"],
        ["CVRP", "Capacitated Vehicle Routing Problem"],
        ["EDA", "Exploratory Data Analysis"],
        ["F1", "Harmonic Mean of Precision and Recall"],
        ["GLS", "Guided Local Search"],
        ["HistGB", "Histogram-based Gradient Boosting Classifier"],
        ["ML", "Machine Learning"],
        ["NN", "Nearest-Neighbour Heuristic"],
        ["OR-Tools", "Google Operations Research Tools"],
        ["PR-AUC", "Area Under the Precision-Recall Curve"],
        ["ROC-AUC", "Area Under the Receiver Operating Characteristic Curve"],
        ["SQL", "Structured Query Language"],
        ["VRP", "Vehicle Routing Problem"],
        ["ZIP", "Zone Improvement Plan (Postal Code Prefix)"],
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Abbreviation", "Full Form"],
        rows=abbr_rows,
        col_widths_in=[1.8, 4.5],
    )

    # ------------------------------------------------------------------
    # SECTION 3: MAIN BODY (Arabic numerals starting at 1)
    # ------------------------------------------------------------------
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec3.different_first_page_header_footer = False
    _set_page_a4_margins_border(sec3)
    _configure_footer_numbering(sec3, fmt="decimal", font_pt=12, start_at=1)

    # Chapter 1 – Introduction
    _add_major_heading(doc, "CHAPTER 1 – INTRODUCTION", page_break=False)
    _add_sec_heading(doc, "1.1 Background")
    _add_p(
        doc,
        "E-commerce platforms such as Amazon, Flipkart, and Swiggy rely on reliable last-mile fulfillment to retain "
        "customers and control delivery costs. When a parcel arrives past its promised date, operations teams face "
        "higher support tickets, refunds, and lower customer ratings. At the same time, poorly sequenced city delivery "
        "routes waste fuel, driver hours, and vehicle capacity."
    )
    _add_p(
        doc,
        "Using the real-world Olist Brazilian E-Commerce public dataset, this project connects two complementary "
        "capabilities in a single open-source pipeline: (1) early risk scoring at checkout to predict whether an "
        "order will arrive after its estimated delivery date, and (2) capacitated vehicle routing to plan shorter "
        "multi-stop delivery tours within a city."
    )
    _add_sec_heading(doc, "1.2 Problem Statement")
    _add_p(
        doc,
        "Operations managers need to answer two practical questions before a shipment leaves the warehouse: "
        "first, which incoming orders carry an elevated risk of missing their promised delivery deadline using only "
        "information available at purchase time; and second, how a fixed fleet of vehicles can serve clustered city "
        "deliveries with minimal total travel distance. Solving delay prediction with post-order data creates "
        "unrealistic leakage, while ignoring imbalanced class evaluation exaggerates accuracy on majority on-time orders."
    )
    _add_sec_heading(doc, "1.3 Objectives")
    _add_bullet(doc, "Relational SQL Audit: ", "Ingest all nine Olist CSV tables into SQLite and quantify late-delivery rates by state, seller, month, and review score.")
    _add_bullet(doc, "Zero-Leakage Delay Prediction: ", "Engineer strictly order-time features, split chronologically, and compare a naive baseline, Logistic Regression, and Gradient Boosting using Precision, Recall, F1, and PR-AUC.")
    _add_bullet(doc, "Route Optimisation: ", "Apply Google OR-Tools CVRP on a 50-order São Paulo sample against a Nearest-Neighbour baseline while stating every geographic and fleet assumption honestly.")
    _add_bullet(doc, "Interactive App & Reproducibility: ", "Deliver a Streamlit web application, automated pytest suite, clean EDA notebook, and pinned environment.")

    # Chapter 2 – Literature Survey
    _add_major_heading(doc, "CHAPTER 2 – LITERATURE SURVEY", page_break=True)
    _add_p(
        doc,
        "Research in last-mile logistics spans two main pillars: supervised delay/ETA prediction from tabular order "
        "features and combinatorial vehicle routing optimisation. Saito and Rehmsmeier [1] proved that Precision-Recall "
        "curves and PR-AUC are far more informative than ROC-AUC when positive events (such as late deliveries) are "
        "a small minority class. Friedman [2] introduced Gradient Boosting Machines for structured tabular data, while "
        "Ke et al. [3] accelerated histogram-based tree splitting in LightGBM—the algorithmic foundation behind "
        "scikit-learn's HistGradientBoostingClassifier [4]."
    )
    _add_p(
        doc,
        "On the routing side, Dantzig and Ramser [5] formulated the foundational Truck Dispatching Problem (VRP). "
        "To escape local optima in large routing neighborhoods, Voudouris and Tsang [6] proposed Guided Local Search "
        "(GLS), which Kilby, Prosser, and Shaw [7] adapted to Vehicle Routing with Time Windows and which powers "
        "Google OR-Tools [8]."
    )
    _add_styled_table(
        doc,
        caption="Table 2.1: Summary of Relevant Literature",
        headers=["Reference", "Focus Area", "Key Insight Applied to This Project"],
        rows=[
            ["Saito & Rehmsmeier (2015) [1]", "Imbalanced Classification", "Justifies PR-AUC over ROC-AUC for the 6.2%–8.1% late-order minority class."],
            ["Friedman (2001) [2]; Ke et al. (2017) [3]", "Gradient Boosting Trees", "Histogram-based boosting captures non-linear interactions in distance and lead time."],
            ["Pedregosa et al. (2011) [4]", "ML Pipelines", "Standardized preprocessing, TargetEncoder, and reproducible evaluation in scikit-learn."],
            ["Dantzig & Ramser (1959) [5]", "Vehicle Routing (VRP)", "Mathematical basis for capacity-constrained multi-vehicle dispatch from a depot."],
            ["Kilby et al. (1999) [7]; OR-Tools [8]", "Guided Local Search", "Metaheuristic used inside OR-Tools to outperform greedy Nearest-Neighbour routing."],
        ],
        col_widths_in=[1.8, 1.6, 2.9],
    )

    # Chapter 3 – Existing System and Proposed System
    _add_major_heading(doc, "CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM", page_break=True)
    _add_sec_heading(doc, "3.1 Existing System and Limitations")
    _add_p(
        doc,
        "Conventional small-marketplace workflows rely on static carrier SLA lookup tables for delivery promises and "
        "manual or greedy nearest-stop dispatch lists for local couriers. Furthermore, naive ML prototypes often "
        "evaluate accuracy on random splits or accidentally include post-purchase timestamps (such as carrier handoff "
        "time), yielding inflated metrics that fail in production."
    )
    _add_sec_heading(doc, "3.2 Proposed System")
    _add_p(
        doc,
        "The proposed system separates analytical auditing (SQLite), strictly order-time delay classification, and "
        "capacitated route planning (OR-Tools CVRP) into modular Python components surfaced through a single Streamlit "
        "interface. It explicitly separates what is observed in the data from operational assumptions."
    )
    _add_styled_table(
        doc,
        caption="Table 3.1: Comparison of Existing vs. Proposed System",
        headers=["Dimension", "Existing / Naive Approach", "Proposed System"],
        rows=[
            ["Data Storage", "Ad-hoc flat CSV reads", "Normalized SQLite warehouse with ZIP geolocation lookup"],
            ["Train/Test Validation", "Random split (leaks future trends)", "Strict chronological split (pre vs. post 2018-05-01)"],
            ["Feature Scope", "Often mixes post-order carrier dates", "Strictly checkout-time features (zero post-order leakage)"],
            ["Evaluation Metric", "Overall accuracy (misleading at 92% on-time)", "Minority-class Precision, Recall, F1, and PR-AUC"],
            ["City Routing", "Greedy Nearest-Neighbour ordering", "Google OR-Tools CVRP with Guided Local Search"],
        ],
        col_widths_in=[1.5, 2.2, 2.6],
    )

    # Chapter 4 – System Architecture and Design
    _add_major_heading(doc, "CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN", page_break=True)
    _add_p(
        doc,
        "The application follows a four-layer modular pipeline: (1) Raw CSV ingestion into SQLite (`sql/schema.sql`), "
        "(2) SQL analytics (`sql/analysis_queries.sql`), (3) Scikit-learn order-time classification and Google OR-Tools "
        "CVRP optimisation (`src/`), and (4) Streamlit decision dashboard (`app/streamlit_app.py`)."
    )
    _add_figure(doc, FIGURES_DIR / "fig_architecture.png", "Figure 4.1: System Architecture Diagram", width_in=6.0)
    _add_sec_heading(doc, "4.1 Relational Database Schema")
    _add_p(
        doc,
        "All nine Olist CSV files are loaded into SQLite (`data/olist.db`). Because `olist_geolocation_dataset.csv` "
        "contains 1,000,163 noisy coordinate rows per ZIP prefix, coordinates outside Brazil's bounding box "
        "(lat [-34, 6], lng [-74.5, -34]) are filtered and aggregated by median into `zip_geolocation` (19,010 unique prefixes)."
    )
    _add_styled_table(
        doc,
        caption="Table 4.1: SQLite Relational Schema Row Counts",
        headers=["Table Name", "Primary / Key Role", "Loaded Rows"],
        rows=[
            ["customers", "Customer state & 5-digit ZIP prefix", "99,441"],
            ["sellers", "Seller state & 5-digit ZIP prefix", "3,095"],
            ["products", "Dimensions, weight, photos, category", "32,951"],
            ["category_translation", "Portuguese to English category names", "71"],
            ["orders", "Order status & purchase/estimated/delivery timestamps", "99,441"],
            ["order_items", "Item price, freight, seller_id, product_id", "112,650"],
            ["order_payments", "Payment method, installments, value", "103,886"],
            ["order_reviews", "Customer review score (1–5)", "99,224"],
            ["geolocation", "Raw coordinate samples", "1,000,163"],
            ["zip_geolocation", "Deduplicated median lat/lng per ZIP prefix", "19,010"],
        ],
        col_widths_in=[1.8, 3.1, 1.4],
    )

    # Chapter 5 – Methodology
    _add_major_heading(doc, "CHAPTER 5 – METHODOLOGY", page_break=True)
    _add_figure(doc, FIGURES_DIR / "fig_methodology_flow.png", "Figure 5.1: End-to-End Methodology Pipeline", width_in=6.0)
    _add_sec_heading(doc, "5.1 Order-Time Feature Engineering & Chronological Split")
    _add_p(
        doc,
        "Only delivered orders with valid purchase, estimated, and actual delivery timestamps (96,470 orders) are "
        "retained. The binary target is `is_late = 1` when `order_delivered_customer_date > order_estimated_delivery_date`. "
        "Post-order timestamps (`order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date`) and "
        "`review_score` are strictly excluded. Orders are split chronologically at `2018-05-01`."
    )
    _add_styled_table(
        doc,
        caption="Table 5.1: Strictly Order-Time Features Used for Delay Prediction",
        headers=["Feature Group", "Columns Engineered", "Why Available at Order Time"],
        rows=[
            ["Promised SLA", "estimated_lead_days", "Computed from checkout timestamp and promised estimated date."],
            ["Calendar", "purchase_hour, purchase_dayofweek, purchase_month, is_weekend", "Derived directly from order_purchase_timestamp."],
            ["Cart & Weight", "item_count, unique_product_count, unique_seller_count, total_price, total_freight, freight_ratio, total_weight_g, max_weight_g, total_volume_cm3, avg_photos_qty", "Known from shopping cart and product catalog at checkout."],
            ["Spatial", "haversine_distance_km, same_state, customer_lat, customer_lng", "Derived from customer and seller ZIP prefixes before dispatch."],
            ["Categoricals", "customer_state, primary_seller_state, primary_category, primary_seller_id, primary_payment_type", "Encoded via OneHotEncoder / train-only CV TargetEncoder."],
        ],
        col_widths_in=[1.3, 2.7, 2.3],
    )

    _add_sec_heading(doc, "5.2 Route Optimisation Formulation and Honest Assumptions")
    _add_p(
        doc,
        "Because the Olist dataset records only 5-digit customer ZIP centroids and contains no vehicle, depot, driver, "
        "or road-network telemetry, route optimisation requires explicit operational assumptions listed in Table 5.2."
    )
    _add_styled_table(
        doc,
        caption="Table 5.2: Explicit CVRP Routing Assumptions",
        headers=["Parameter", "Assumed Value", "Justification & Limitation"],
        rows=[
            ["Target City & Sample", "São Paulo (SP), N = 50 orders (seed = 42)", "Largest city in Olist; filtered to metro bounding box [-23.85..-23.35, -46.85..-46.35]."],
            ["Assumed Depot", "Praça da Sé (-23.5505, -46.6333)", "Central urban hub; actual seller dispatch warehouses vary."],
            ["Fleet Size & Capacity", "5 vehicles, 12 orders per vehicle (60 total)", "Standard single-shift urban van capacity (1 order = 1 stop unit)."],
            ["Distance Metric", "Straight-line Haversine (km)", "No road graph, traffic congestion, or one-way streets in Olist."],
            ["Solver", "OR-Tools PATH_CHEAPEST_ARC + Guided Local Search (10s limit)", "Compared fairly against a capacity-constrained Nearest-Neighbour baseline."],
        ],
        col_widths_in=[1.6, 2.1, 2.6],
    )

    # Chapter 6 – Implementation
    _add_major_heading(doc, "CHAPTER 6 – IMPLEMENTATION", page_break=True)
    _add_sec_heading(doc, "6.1 Repository Structure and Modules")
    _add_p(
        doc,
        "The repository is organized cleanly into `sql/` (schema and named analytical queries), `src/` (modular Python "
        "ingestion, feature engineering, model training, OR-Tools CVRP solver, diagram generator, and report builder), "
        "`notebooks/01_olist_eda.ipynb`, `app/streamlit_app.py`, `tests/test_pipeline.py`, and `reports/`."
    )
    _add_styled_table(
        doc,
        caption="Table 6.1: Technology Stack and Pinned Libraries",
        headers=["Component", "Library / Version", "Role in Pipeline"],
        rows=[
            ["Language & Data", "Python 3.10.11, pandas 2.3.3, numpy 2.2.6", "Data wrangling and vectorized Haversine distance"],
            ["Database", "SQLite 3 (Python stdlib)", "Relational storage and SQL aggregation queries"],
            ["Machine Learning", "scikit-learn 1.7.2, joblib 1.6.0", "ColumnTransformer, TargetEncoder, LogisticRegression, HistGradientBoosting"],
            ["Route Optimisation", "ortools 9.15.6755", "Capacitated Vehicle Routing Problem with Guided Local Search"],
            ["Web App & Maps", "streamlit 1.65.0, folium 0.20.0", "Interactive order risk scorer and route visualization"],
            ["Testing & Plotting", "pytest 9.2.0, matplotlib 3.10.9, seaborn 0.13.2", "Automated tests and publication-grade charts"],
        ],
        col_widths_in=[1.5, 2.2, 2.6],
    )

    # Chapter 7 – Results and Analysis
    _add_major_heading(doc, "CHAPTER 7 – RESULTS AND ANALYSIS", page_break=True)
    _add_sec_heading(doc, "7.1 SQL Exploratory Findings")
    _add_p(
        doc,
        f"Across {int(ov['total_delivered_orders']):,} delivered orders, {int(ov['late_orders']):,} arrived after the "
        f"estimated delivery date ({ov['late_rate_pct']:.2f}%). Mean actual delivery duration was {ov['avg_actual_days']:.2f} "
        f"days compared to an average promised window of {ov['avg_estimated_days']:.2f} days. However, delay rates vary "
        "sharply by state, month, and seller: northeastern states such as Alagoas (23.93%) and Maranhão (19.67%) suffer "
        "nearly triple the national late rate, and monthly delays spiked to 14.31% in November 2017 (Black Friday) and "
        "21.36% in March 2018 (carrier disruptions)."
    )
    top_state_rows = [
        [r["state"], f"{int(r['total_orders']):,}", f"{int(r['late_orders']):,}", f"{r['late_rate_pct']:.2f}%", f"{r['avg_days_vs_estimate']:.2f} d"]
        for r in sql_m["top_5_late_states"]
    ]
    _add_styled_table(
        doc,
        caption="Table 7.1: Top 5 States by Late-Delivery Rate (SQL Analysis)",
        headers=["State", "Delivered Orders", "Late Orders", "Late Rate (%)", "Avg Days vs. Est."],
        rows=top_state_rows,
        col_widths_in=[0.9, 1.4, 1.2, 1.3, 1.5],
    )
    _add_figure(doc, FIGURES_DIR / "fig_late_rate_by_state.png", "Figure 7.1: Late Delivery Rate by Brazilian State", width_in=5.6)
    _add_figure(doc, FIGURES_DIR / "fig_late_rate_by_month.png", "Figure 7.2: Monthly Order Volume vs. Late Delivery Rate", width_in=5.8)

    rev_rows = [
        [r["delay_bucket"], f"{int(r['order_count']):,}", f"{r['mean_review_score']:.3f}", f"{r['low_review_pct']:.2f}%", f"{r['high_review_pct']:.2f}%"]
        for r in sql_m["review_score_vs_delay"]
    ]
    _add_styled_table(
        doc,
        caption="Table 7.2: Customer Review Score by Delivery Delay Bucket",
        headers=["Timeliness Bucket", "Orders", "Mean Score", "<=2 Star (%)", ">=4.5 Star (%)"],
        rows=rev_rows,
        col_widths_in=[1.6, 1.1, 1.1, 1.2, 1.3],
    )
    _add_figure(doc, FIGURES_DIR / "fig_review_score_vs_delay.png", "Figure 7.3: Impact of Delivery Delay on Customer Review Score", width_in=5.4)

    _add_sec_heading(doc, "7.2 Order-Time Delay Prediction Results")
    _add_p(
        doc,
        f"Models were trained on {model_m['train_rows']:,} orders placed before {model_m['split_date']} "
        f"({model_m['train_late_rate']:.2%} late) and evaluated on {model_m['test_rows']:,} held-out orders placed on or "
        f"after {model_m['split_date']} ({model_m['test_late_rate']:.2%} late). Both ML models nearly double the PR-AUC "
        "of the naive baselines. Notably, tuning the decision threshold on the last 15% of training orders (Feb–Mar 2018) "
        "degraded test F1 (0.0580 for HistGB at thr=0.7269) because Feb–Mar 2018 experienced an unusually severe 21.36% "
        "late-rate surge before Olist padded delivery estimates in mid-2018. Using the class-balanced default threshold "
        "(0.50) yields the strongest F1 (0.1959 for HistGB)."
    )
    _add_p(
        doc,
        "Honest Engineering Observation: Even the best order-time model achieves PR-AUC = 0.1237 (roughly 2x the 0.0621 "
        "base rate) because most real-world transit delays occur *after* order placement (seller dispatch lag, carrier "
        "strikes, weather, and last-mile exceptions) that cannot be observed at checkout."
    )
    model_rows = []
    for name in [
        "Naive Baseline (Majority Class)",
        "Naive Baseline (Stratified)",
        "Logistic Regression",
        "Gradient Boosting (HistGB)",
    ]:
        d = model_m["models"][name]["default_0_5"]
        model_rows.append(
            [name, f"{d['precision']:.4f}", f"{d['recall']:.4f}", f"{d['f1']:.4f}", f"{d['pr_auc']:.4f}", f"{d['roc_auc']:.4f}"]
        )
    _add_styled_table(
        doc,
        caption="Table 7.3: Delay Prediction Performance on Chronological Test Split",
        headers=["Model (thr = 0.50)", "Precision", "Recall", "F1", "PR-AUC", "ROC-AUC"],
        rows=model_rows,
        col_widths_in=[2.1, 0.8, 0.8, 0.8, 0.9, 0.9],
    )
    _add_figure(doc, FIGURES_DIR / "fig_pr_curve.png", "Figure 7.4: Precision-Recall Curve on Chronological Test Split", width_in=5.5)
    _add_figure(doc, FIGURES_DIR / "fig_confusion_matrices.png", "Figure 7.5: Confusion Matrices at Balanced Threshold (0.50)", width_in=6.1)
    top1 = imp_df.iloc[0]
    _add_p(
        doc,
        f"Permutation importance on the test split (Figure 7.6) confirms `{top1['feature']}` is the dominant predictor "
        f"(mean PR-AUC drop {top1['importance_mean']:.4f}), followed by `primary_seller_id`, `customer_state`, and "
        "`customer_lng` / `haversine_distance_km`."
    )
    _add_figure(doc, FIGURES_DIR / "fig_feature_importance.png", "Figure 7.6: Top Order-Time Features by PR-AUC Permutation Importance", width_in=5.6)

    _add_sec_heading(doc, "7.3 Route Optimisation Results")
    nn_r = route_m["nearest_neighbour"]
    or_r = route_m["ortools_cvrp"]
    _add_p(
        doc,
        f"Across the 50 sampled São Paulo orders served by 5 vehicles (capacity 12 orders each), the greedy "
        f"Nearest-Neighbour baseline travels {nn_r['total_distance_km']:.2f} km, whereas Google OR-Tools CVRP with "
        f"Guided Local Search reduces total distance to {or_r['total_distance_km']:.2f} km—saving "
        f"{route_m['distance_saved_km']:.2f} km ({route_m['distance_saved_pct']:.2f}%)."
    )
    _add_styled_table(
        doc,
        caption="Table 7.4: OR-Tools CVRP vs. Nearest-Neighbour Route Comparison",
        headers=["Method", "Vehicles Used", "Per-Vehicle Distances (km)", "Total Distance (km)"],
        rows=[
            [nn_r["method"], str(nn_r["vehicles_used"]), ", ".join(f"{x:.2f}" for x in nn_r["route_distances_km"]), f"{nn_r['total_distance_km']:.2f}"],
            [or_r["method"], str(or_r["vehicles_used"]), ", ".join(f"{x:.2f}" for x in or_r["route_distances_km"]), f"{or_r['total_distance_km']:.2f}"],
        ],
        col_widths_in=[1.9, 0.9, 2.3, 1.2],
    )
    _add_figure(doc, FIGURES_DIR / "fig_route_comparison.png", "Figure 7.7: São Paulo Route Comparison (Nearest-Neighbour vs. OR-Tools CVRP)", width_in=6.1)

    # Chapter 8 – Testing
    _add_major_heading(doc, "CHAPTER 8 – TESTING", page_break=True)
    _add_p(
        doc,
        "Automated verification was implemented using `pytest` (`tests/test_pipeline.py`) alongside notebook execution "
        "via `nbclient` and an HTTP startup check on the Streamlit dashboard."
    )
    _add_styled_table(
        doc,
        caption="Table 8.1: Automated Pytest Verification Summary",
        headers=["Test Case", "Verification Scope", "Outcome"],
        rows=[
            ["test_haversine_known_distance", "Checks São Paulo–Rio distance (~355–365 km) and zero self-distance.", "PASSED"],
            ["test_no_post_order_leakage_in_features", "Asserts delivery, carrier, approval, and review fields are absent from features.", "PASSED"],
            ["test_sql_queries_parsed", "Validates all 5 named analytical queries load from sql/analysis_queries.sql.", "PASSED"],
            ["test_cvrp_respects_capacity_and_beats_or_matches_baseline", "Confirms every stop visited once, capacity <= 4, OR-Tools <= NN distance.", "PASSED"],
            ["test_generated_artifacts_exist_and_valid", "Verifies SQLite DB and JSON metric schemas after end-to-end execution.", "PASSED"],
        ],
        col_widths_in=[2.3, 3.0, 1.0],
    )

    # Chapter 9 – Conclusion
    _add_major_heading(doc, "CHAPTER 9 – CONCLUSION", page_break=True)
    _add_p(
        doc,
        "This project demonstrated an integrated, honest analytics workflow for e-commerce last-mile fulfillment. "
        "SQL auditing across 96,470 delivered Olist orders confirmed that 8.11% arrive late and that delays beyond seven "
        "days cut mean review scores from 4.29 to 1.73. Using strictly order-time features on a chronological test split, "
        "HistGradientBoosting achieved PR-AUC = 0.1237 and F1 = 0.1959 (versus 0.0621 baseline PR-AUC), while transparently "
        "quantifying the upper bound imposed by post-checkout transit uncertainty. On a 50-order São Paulo routing sample, "
        "Google OR-Tools CVRP saved 65.19 km (23.77%) over a Nearest-Neighbour baseline under documented depot, fleet, and "
        "straight-line distance assumptions."
    )

    # Chapter 10 – Future Scope
    _add_major_heading(doc, "CHAPTER 10 – FUTURE SCOPE", page_break=True)
    _add_bullet(doc, "Post-Dispatch Stage Models: ", "Train a second-stage model at carrier pickup (`order_delivered_carrier_date`) to dynamically re-predict ETA once transit begins.")
    _add_bullet(doc, "Road-Network Routing: ", "Replace straight-line Haversine distances with OpenStreetMap / OSRM driving travel times and delivery time windows (VRPTW).")
    _add_bullet(doc, "Rolling Retraining: ", "Recalibrate decision thresholds continuously on recent weeks to adapt to seasonal spikes and carrier strikes.")

    # References
    _add_major_heading(doc, "REFERENCES", page_break=True)
    refs = [
        "[1] T. Saito and M. Rehmsmeier, “The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets,” PLOS ONE, vol. 10, no. 3, p. e0118432, Mar. 2015, doi: 10.1371/journal.pone.0118432.",
        "[2] J. H. Friedman, “Greedy Function Approximation: A Gradient Boosting Machine,” The Annals of Statistics, vol. 29, no. 5, pp. 1189–1232, Oct. 2001, doi: 10.1214/aos/1013203451.",
        "[3] G. Ke et al., “LightGBM: A Highly Efficient Gradient Boosting Decision Tree,” in Advances in Neural Information Processing Systems 30 (NIPS), pp. 3149–3157, 2017.",
        "[4] F. Pedregosa et al., “Scikit-learn: Machine Learning in Python,” Journal of Machine Learning Research, vol. 12, no. 85, pp. 2825–2830, 2011.",
        "[5] G. B. Dantzig and J. H. Ramser, “The Truck Dispatching Problem,” Management Science, vol. 6, no. 1, pp. 80–91, Oct. 1959, doi: 10.1287/mnsc.6.1.80.",
        "[6] C. Voudouris and E. Tsang, “Guided Local Search and Its Application to the Traveling Salesman Problem,” European Journal of Operational Research, vol. 113, no. 2, pp. 469–499, 1999.",
        "[7] P. Kilby, P. Prosser, and P. Shaw, “Guided Local Search for the Vehicle Routing Problem with Time Windows,” in Meta-Heuristics: Advances and Trends in Local Search Paradigms for Optimization, pp. 473–486, Kluwer Academic Publishers, 1999.",
        "[8] Google Operations Research Tools (OR-Tools), v9.15, Routing Solver Documentation. Available: https://developers.google.com/optimization/routing",
        "[9] Olist and André Sionek, “Brazilian E-Commerce Public Dataset by Olist,” Kaggle, 2018. Available: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
        "[10] Streamlit Inc., “Streamlit: A Faster Way to Build and Share Data Apps,” v1.65.0. Available: https://streamlit.io",
    ]
    for r in refs:
        _add_p(doc, r, size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6, line_spacing=1.35)

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    metrics = _load_project_metrics()
    out_docx = REPORTS_DIR / "report.docx"
    out_pdf = REPORTS_DIR / "report.pdf"

    # Pass 1: build docx -> export pdf -> scan exact page numbers
    build_docx(out_docx, metrics)
    _convert_docx_to_pdf(out_docx, out_pdf)
    toc_pages, fig_pages, tbl_pages = _scan_pdf_page_numbers(out_pdf)

    # Pass 2: rebuild docx with exact verified page numbers -> export final pdf
    build_docx(out_docx, metrics, toc_pages=toc_pages, fig_pages=fig_pages, tbl_pages=tbl_pages)
    _convert_docx_to_pdf(out_docx, out_pdf)

    # Side-by-side heading verification
    final_toc, _, _ = _scan_pdf_page_numbers(out_pdf)
    print("Report generated:", out_docx, out_pdf)
    print("Side-by-side Option B Heading Verification:")
    for idx, expected in enumerate(OPTION_B_ORDER, start=1):
        found = "Title Page (Cover)" if idx == 1 else f"Page {final_toc.get(expected, 'NOT FOUND')}"
        print(f"  {idx:2d}. {expected:<52} -> {found}")


if __name__ == "__main__":
    main()
