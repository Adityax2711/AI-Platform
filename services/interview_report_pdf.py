"""ReportLab PDF Exporter for HireAI Mock Interview Reports & Hiring Panel Scorecards."""

import io
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from services.interview_engine import CATEGORY_KEYS


def _esc(val: Any) -> str:
    return escape(str(val or "").strip())


def generate_interview_report_pdf(report: Dict[str, Any]) -> bytes:
    """Render an evidence-based interview report & 1-5 rubric scorecard as a selectable PDF."""
    buf = io.BytesIO()
    margin = 0.65 * inch
    usable_w = LETTER[0] - (2 * margin)

    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"HireAI Interview Report - {report.get('role', 'Candidate')}",
        author="HireAI Interview Assistant",
    )

    navy = colors.HexColor("#253858")
    violet = colors.HexColor("#6D56C8")
    muted = colors.HexColor("#526484")
    rule_col = colors.HexColor("#B9A7FF")
    tint_bg = colors.HexColor("#F4F1FF")

    styles = {
        "title": ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=navy, spaceAfter=4),
        "sub": ParagraphStyle("Sub", fontName="Helvetica", fontSize=9.5, leading=13, textColor=muted, spaceAfter=10),
        "h2": ParagraphStyle("H2", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=violet, spaceBefore=12, spaceAfter=4),
        "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=9.3, leading=13.5, textColor=navy, spaceAfter=4),
        "bold": ParagraphStyle("Bold", fontName="Helvetica-Bold", fontSize=9.5, leading=13.5, textColor=navy, spaceAfter=2),
        "bullet": ParagraphStyle("Bullet", fontName="Helvetica", fontSize=9.1, leading=13, textColor=navy, leftIndent=12, firstLineIndent=-8, spaceAfter=2.5),
        "small": ParagraphStyle("Small", fontName="Helvetica-Oblique", fontSize=8.2, leading=11.5, textColor=muted, spaceBefore=6),
    }

    story: List[Any] = []

    story.append(Paragraph(f"HireAI Practice Interview Report — {_esc(report.get('role'))}", styles["title"]))
    meta_line = (
        f"Seniority: {_esc(report.get('seniority'))}  |  "
        f"Type: {_esc(report.get('interview_type'))}  |  "
        f"Difficulty: {_esc(report.get('difficulty'))}  |  "
        f"Questions Answered: {report.get('questions_answered', 0)}/{report.get('target_questions', 0)}"
    )
    story.append(Paragraph(meta_line, styles["sub"]))

    # Summary KPI Box
    kpi_tbl = Table(
        [[
            Paragraph(f"<b>Overall Score:</b> {report.get('overall_score', 0)} / 100", styles["bold"]),
            Paragraph(f"<b>Assessment:</b> {_esc(report.get('assessment_band', 'N/A'))}", styles["bold"]),
        ]],
        colWidths=[usable_w * 0.5, usable_w * 0.5],
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), tint_bg),
        ("BOX", (0, 0), (-1, -1), 0.7, rule_col),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 8))

    # 1-5 Rubric Scorecard Table
    story.append(Paragraph("STANDARDIZED 1–5 RUBRIC SCORECARD", styles["h2"]))
    story.append(HRFlowable(width="100%", thickness=0.7, color=rule_col, spaceAfter=6))

    cat_scores = report.get("category_scores") or {}
    table_rows = [[
        Paragraph("<b>Category</b>", styles["bold"]),
        Paragraph("<b>Avg Score (1–5)</b>", styles["bold"]),
        Paragraph("<b>Normalized (%)</b>", styles["bold"]),
    ]]
    for k in CATEGORY_KEYS:
        item = cat_scores.get(k) or {}
        table_rows.append([
            Paragraph(_esc(item.get("label", k)), styles["body"]),
            Paragraph(f"{item.get('average', 0)} / 5", styles["body"]),
            Paragraph(f"{item.get('score_100', 0)}%", styles["body"]),
        ])

    score_tbl = Table(table_rows, colWidths=[usable_w * 0.52, usable_w * 0.24, usable_w * 0.24])
    score_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), tint_bg),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3F0")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(score_tbl)

    # Strengths, Gaps, Revision & Notes
    def _add_bullets(heading: str, items: List[str]) -> None:
        if not items:
            return
        story.append(Paragraph(heading.upper(), styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=5))
        for it in items:
            story.append(Paragraph(f"&#8226;  {_esc(it)}", styles["bullet"]))

    _add_bullets("Technical Knowledge Gaps", report.get("technical_knowledge_gaps") or [])
    _add_bullets("Communication Improvement Suggestions", report.get("communication_suggestions") or [])
    _add_bullets("Recommended Topics for Revision", report.get("revision_topics") or [])

    if report.get("project_feedback"):
        story.append(Paragraph("PROJECT EXPLANATION FEEDBACK", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=5))
        story.append(Paragraph(_esc(report["project_feedback"]), styles["body"]))

    if report.get("next_practice_plan") or report.get("interviewer_notes"):
        story.append(Paragraph("INTERVIEWER NOTES & NEXT PRACTICE SESSION", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=5))
        if report.get("interviewer_notes"):
            story.append(Paragraph(f"<b>Notes:</b> {_esc(report['interviewer_notes'])}", styles["body"]))
        if report.get("next_practice_plan"):
            story.append(Paragraph(f"<b>Suggested Next Practice:</b> {_esc(report['next_practice_plan'])}", styles["body"]))

    # Question-wise Evaluations
    turns = report.get("turns") or []
    if turns:
        story.append(Paragraph("QUESTION-WISE EVALUATIONS", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=6))
        for t in turns:
            ev = t.get("evaluation") or {}
            block = [
                Paragraph(f"<b>Q{t.get('turn_number')}: {_esc(t.get('question'))}</b>  (Score: {t.get('turn_score_100', 0)}/100)", styles["bold"]),
                Paragraph(f"<b>Candidate Answer:</b> {_esc(t.get('answer'))}", styles["body"]),
                Paragraph(f"<b>Suggested Improvement:</b> {_esc(ev.get('suggested_improvement'))}", styles["body"]),
            ]
            if ev.get("stronger_answer_example"):
                block.append(Paragraph(f"<b>Stronger Answer Example:</b> {_esc(ev.get('stronger_answer_example'))}", styles["body"]))
            block.append(Spacer(1, 6))
            story.append(KeepTogether(block))

    # Disclaimer
    story.append(Paragraph(_esc(report.get("disclaimer") or "Practice assessment only; not a guaranteed hiring outcome."), styles["small"]))

    doc.build(story)
    pdf_bytes = buf.getvalue()
    buf.close()
    return pdf_bytes
