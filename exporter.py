"""
보고서 dict -> Word(.docx) / PDF 내보내기.
- docx: python-docx
- pdf: reportlab (한글 폰트 자동 탐색/내장)
"""
import os
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


PRIMARY = RGBColor(0x1F, 0x4E, 0x79)


def export_docx(report, path):
    doc = Document()

    # 제목
    h = doc.add_heading(report.get("title", "과제연구 보고서"), level=0)
    for run in h.runs:
        run.font.color.rgb = PRIMARY
    sub = doc.add_paragraph("2026 융합과학교육원 과제연구 보고서")
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()

    def section(num, title):
        p = doc.add_heading(f"{num}. {title}", level=1)
        for r in p.runs:
            r.font.color.rgb = PRIMARY
        return p

    # 01 개요
    section("01", "과제연구 개요")
    ov = report.get("overview", {})
    for label, key in [("연구 목적", "purpose"), ("연구 방법", "method"), ("결론 및 의의", "conclusion")]:
        doc.add_heading(label, level=2)
        doc.add_paragraph(str(ov.get(key, "")))

    # 02 팀
    section("02", "팀 구성 및 역할")
    team = report.get("team", [])
    if team:
        t = doc.add_table(rows=1, cols=2)
        t.style = "Light Grid Accent 1"
        t.rows[0].cells[0].text = "이름"
        t.rows[0].cells[1].text = "역할"
        for m in team:
            row = t.add_row().cells
            row[0].text = str(m.get("name", ""))
            row[1].text = str(m.get("role", ""))

    # 03 동기·목적
    section("03", "연구 동기 및 목적")
    for para in str(report.get("motivation", "")).split("\n"):
        if para.strip():
            doc.add_paragraph(para.strip())

    # 04 선행연구
    section("04", "선행 연구 및 이론적 배경")
    for item in report.get("background", []):
        doc.add_heading(str(item.get("title", "")), level=2)
        doc.add_paragraph(str(item.get("content", "")))

    # 05 연구 방법
    section("05", "연구 방법 및 과정")
    for i, item in enumerate(report.get("method", []), 1):
        doc.add_heading(f"{i}. {item.get('title', '')}", level=2)
        doc.add_paragraph(str(item.get("content", "")))

    # 06 연구 결과
    section("06", "연구 결과")
    results = report.get("results", [])
    if results:
        t = doc.add_table(rows=1, cols=3)
        t.style = "Light Grid Accent 1"
        hdr = t.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text = "성과 지표", "수치/결과", "설명"
        for r in results:
            c = t.add_row().cells
            c[0].text = str(r.get("indicator", ""))
            c[1].text = str(r.get("value", ""))
            c[2].text = str(r.get("desc", ""))

    # 07 결론·고찰
    section("07", "결론 및 고찰")
    disc = report.get("discussion", {})
    doc.add_heading("주요 결과 요약 및 해석", level=2)
    doc.add_paragraph(str(disc.get("summary", "")))
    doc.add_heading("개선사항", level=2)
    for imp in disc.get("improvements", []):
        doc.add_paragraph(str(imp), style="List Bullet")
    doc.add_heading("연구의 의의 및 향후 방향", level=2)
    doc.add_paragraph(str(disc.get("significance", "")))

    # 08 참고문헌
    section("08", "참고문헌")
    for i, ref in enumerate(report.get("references", []), 1):
        doc.add_paragraph(f"[{i}] {ref}")

    doc.save(path)
    return path


# ---------------- PDF ----------------
def _find_korean_font():
    candidates = [
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "C:/Windows/Fonts/malgun.ttf",
        "C:/Windows/Fonts/malgunbd.ttf",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        "/Library/Fonts/AppleGothic.ttf",
    ]
    # 번들된 폰트 (PyInstaller)
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.insert(0, os.path.join(here, "assets", "NanumGothic.ttf"))
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def export_pdf(report, path):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                    TableStyle, ListFlowable, ListItem)
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    font_path = _find_korean_font()
    base_font = "Helvetica"
    if font_path:
        try:
            pdfmetrics.registerFont(TTFont("KFont", font_path))
            base_font = "KFont"
        except Exception:
            base_font = "Helvetica"

    styles = getSampleStyleSheet()
    pc = colors.HexColor("#1F4E79")
    title_style = ParagraphStyle("t", parent=styles["Title"], fontName=base_font, textColor=pc, fontSize=22, leading=28)
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName=base_font, textColor=pc, fontSize=15, leading=20, spaceBefore=14)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName=base_font, fontSize=12, leading=16, spaceBefore=8)
    body = ParagraphStyle("b", parent=styles["BodyText"], fontName=base_font, fontSize=10.5, leading=16)

    story = []
    story.append(Paragraph(report.get("title", "과제연구 보고서"), title_style))
    story.append(Paragraph("2026 융합과학교육원 과제연구 보고서", body))
    story.append(Spacer(1, 10))

    def H1(t): story.append(Paragraph(t, h1))
    def H2(t): story.append(Paragraph(t, h2))
    def P(t): story.append(Paragraph(str(t).replace("\n", "<br/>"), body))

    def make_table(data):
        tbl = Table(data, hAlign="LEFT", colWidths=None)
        tbl.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), base_font),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("BACKGROUND", (0, 0), (-1, 0), pc),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#AAAAAA")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3F8")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 6))

    H1("01. 과제연구 개요")
    ov = report.get("overview", {})
    for label, key in [("연구 목적", "purpose"), ("연구 방법", "method"), ("결론 및 의의", "conclusion")]:
        H2(label); P(ov.get(key, ""))

    H1("02. 팀 구성 및 역할")
    team = report.get("team", [])
    if team:
        data = [["이름", "역할"]] + [[Paragraph(str(m.get("name", "")), body), Paragraph(str(m.get("role", "")), body)] for m in team]
        make_table(data)

    H1("03. 연구 동기 및 목적")
    P(report.get("motivation", ""))

    H1("04. 선행 연구 및 이론적 배경")
    for item in report.get("background", []):
        H2(item.get("title", "")); P(item.get("content", ""))

    H1("05. 연구 방법 및 과정")
    for i, item in enumerate(report.get("method", []), 1):
        H2(f"{i}. {item.get('title', '')}"); P(item.get("content", ""))

    H1("06. 연구 결과")
    results = report.get("results", [])
    if results:
        data = [["성과 지표", "수치/결과", "설명"]] + [
            [Paragraph(str(r.get("indicator", "")), body), Paragraph(str(r.get("value", "")), body),
             Paragraph(str(r.get("desc", "")), body)] for r in results]
        make_table(data)

    H1("07. 결론 및 고찰")
    disc = report.get("discussion", {})
    H2("주요 결과 요약 및 해석"); P(disc.get("summary", ""))
    H2("개선사항")
    items = [ListItem(Paragraph(str(x), body)) for x in disc.get("improvements", [])]
    if items:
        story.append(ListFlowable(items, bulletType="bullet"))
    H2("연구의 의의 및 향후 방향"); P(disc.get("significance", ""))

    H1("08. 참고문헌")
    for i, ref in enumerate(report.get("references", []), 1):
        P(f"[{i}] {ref}")

    doc = SimpleDocTemplate(path, pagesize=A4,
                            leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm)
    doc.build(story)
    return path
