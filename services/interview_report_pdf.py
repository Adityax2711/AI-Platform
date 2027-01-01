"""ReportLab PDF Exporter for HireAI MNC-Level Mock Interview Reports & Scorecards."""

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


def _esc(val: Any) -> str:
    return escape(str(val or "").strip())


def generate_interview_report_pdf(report: Dict[str, Any]) -> bytes:
    """Render an evidence-based MNC interview report & weighted rubric scorecard as a selectable PDF."""
    buf = io.BytesIO()
    margin = 0.62 * inch
    usable_w = LETTER[0] - (2 * margin)

    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=0.58 * inch,
        bottomMargin=0.58 * inch,
        title=f"HireAI Interview Report - {report.get('role', 'Candidate')}",
        author="HireAI Interview Intelligence Engine",
    )

    navy = colors.HexColor("#253858")
    violet = colors.HexColor("#6D56C8")
    muted = colors.HexColor("#526484")
    rule_col = colors.HexColor("#B9A7FF")
    tint_bg = colors.HexColor("#F4F1FF")

    styles = {
        "title": ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=16.5, leading=20.5, textColor=navy, spaceAfter=3),
        "sub": ParagraphStyle("Sub", fontName="Helvetica", fontSize=9.2, leading=13, textColor=muted, spaceAfter=10),
        "h2": ParagraphStyle("H2", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=violet, spaceBefore=11, spaceAfter=3),
        "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=9.2, leading=13.2, textColor=navy, spaceAfter=4),
        "bold": ParagraphStyle("Bold", fontName="Helvetica-Bold", fontSize=9.4, leading=13.2, textColor=navy, spaceAfter=2),
        "bullet": ParagraphStyle("Bullet", fontName="Helvetica", fontSize=9.0, leading=12.8, textColor=navy, leftIndent=12, firstLineIndent=-8, spaceAfter=2.2),
        "small": ParagraphStyle("Small", fontName="Helvetica-Oblique", fontSize=8.0, leading=11.5, textColor=muted, spaceBefore=8),
    }

    story: List[Any] = []

    story.append(Paragraph(f"HireAI Practice Interview Report — {_esc(report.get('role'))}", styles["title"]))
    meta_line = (
        f"Style: {_esc(report.get('company_style', 'General Top MNC interview'))}  |  "
        f"Seniority: {_esc(report.get('seniority'))}  |  "
        f"Round: {_esc(report.get('interview_type'))}  |  "
        f"Difficulty: {_esc(report.get('difficulty'))}  |  "
        f"Answered: {report.get('questions_answered', 0)}/{report.get('target_questions', 0)}"
    )
    story.append(Paragraph(meta_line, styles["sub"]))

    kpi_tbl = Table(
        [[
            Paragraph(f"<b>Overall Score:</b> {report.get('overall_score', 0)} / 100", styles["bold"]),
            Paragraph(f"<b>Assessment:</b> {_esc(report.get('assessment_band', 'N/A'))}", styles["bold"]),
            Paragraph(f"<b>Duration:</b> {report.get('duration_minutes', 30)} min", styles["bold"]),
        ]],
        colWidths=[usable_w * 0.36, usable_w * 0.38, usable_w * 0.26],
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
    story.append(Spacer(1, 6))

    # Category Rubric Scorecard
    cat_scores = report.get("category_scores") or {}
    if cat_scores:
        story.append(Paragraph("WEIGHTED 1–5 RUBRIC SCORECARD", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.7, color=rule_col, spaceAfter=5))
        table_rows = [[
            Paragraph("<b>Category</b>", styles["bold"]),
            Paragraph("<b>Weight</b>", styles["bold"]),
            Paragraph("<b>Avg (1–5)</b>", styles["bold"]),
            Paragraph("<b>Score (%)</b>", styles["bold"]),
        ]]
        for item in cat_scores.values():
            w_str = f"{item.get('weight_pct', '—')}%" if item.get("weight_pct") is not None else "—"
            table_rows.append([
                Paragraph(_esc(item.get("label", "")), styles["body"]),
                Paragraph(w_str, styles["body"]),
                Paragraph(f"{item.get('average', 0)} / 5", styles["body"]),
                Paragraph(f"{item.get('score_100', 0)}%", styles["body"]),
            ])
        score_tbl = Table(table_rows, colWidths=[usable_w * 0.44, usable_w * 0.16, usable_w * 0.20, usable_w * 0.20])
        score_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), tint_bg),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3F0")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(score_tbl)

    # Round-wise Performance
    round_perf = report.get("round_performance") or []
    if round_perf:
        story.append(Paragraph("ROUND-WISE PERFORMANCE", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=5))
        rp_rows = [[
            Paragraph("<b>Interview Round</b>", styles["bold"]),
            Paragraph("<b>Questions</b>", styles["bold"]),
            Paragraph("<b>Avg Score</b>", styles["bold"]),
        ]]
        for rp in round_perf:
            rp_rows.append([
                Paragraph(_esc(rp.get("round")), styles["body"]),
                Paragraph(str(rp.get("questions", 0)), styles["body"]),
                Paragraph(f"{rp.get('avg_score_100', 0)}%", styles["body"]),
            ])
        rp_tbl = Table(rp_rows, colWidths=[usable_w * 0.58, usable_w * 0.20, usable_w * 0.22])
        rp_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), tint_bg),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3F0")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(rp_tbl)

    def _add_bullets(heading: str, items: List[str]) -> None:
        if not items:
            return
        story.append(Paragraph(heading.upper(), styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=4))
        for it in items:
            story.append(Paragraph(f"&#8226;  {_esc(it)}", styles["bullet"]))

    _add_bullets("Incorrect Concepts Identified", report.get("incorrect_concepts") or [])
    _add_bullets("Technical Knowledge Gaps & Missed Concepts", report.get("technical_knowledge_gaps") or report.get("missed_concepts") or [])
    _add_bullets("Communication Improvement Suggestions", report.get("communication_suggestions") or [])
    _add_bullets("Recommended Learning Roadmap", report.get("learning_roadmap") or report.get("revision_topics") or [])

    for title, key in (
        ("Coding Feedback", "coding_feedback"),
        ("System Design Feedback", "system_design_feedback"),
        ("Project Explanation Feedback", "project_feedback"),
    ):
        val = (report.get(key) or "").strip()
        if val:
            story.append(Paragraph(title.upper(), styles["h2"]))
            story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=4))
            story.append(Paragraph(_esc(val), styles["body"]))

    if report.get("next_practice_plan") or report.get("interviewer_notes"):
        story.append(Paragraph("INTERVIEWER NOTES & NEXT PRACTICE SESSION", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=4))
        if report.get("interviewer_notes"):
            story.append(Paragraph(f"<b>Notes:</b> {_esc(report['interviewer_notes'])}", styles["body"]))
        if report.get("next_practice_plan"):
            story.append(Paragraph(f"<b>Next Practice Plan:</b> {_esc(report['next_practice_plan'])}", styles["body"]))

    turns = report.get("turns") or []
    if turns:
        story.append(Paragraph("QUESTION-WISE EVALUATIONS", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.6, color=rule_col, spaceAfter=5))
        for t in turns:
            ev = t.get("evaluation") or {}
            block = [
                Paragraph(
                    f"<b>Q{t.get('turn_number')} [{_esc(t.get('interview_round') or t.get('topic'))}]: {_esc(t.get('question'))}</b>  ({t.get('turn_score_100', 0)}/100)",
                    styles["bold"],
                ),
                Paragraph(f"<b>Candidate Answer:</b> {_esc(t.get('answer'))}", styles["body"]),
                Paragraph(f"<b>Suggested Improvement:</b> {_esc(ev.get('suggested_improvement'))}", styles["body"]),
            ]
            if ev.get("stronger_answer_example"):
                block.append(Paragraph(f"<b>Stronger Answer Example:</b> {_esc(ev.get('stronger_answer_example'))}", styles["body"]))
            block.append(Spacer(1, 5))
            story.append(KeepTogether(block))

    story.append(Paragraph(_esc(report.get("disclaimer") or "Practice assessment only; not a guaranteed hiring outcome."), styles["small"]))

    doc.build(story)
    pdf_bytes = buf.getvalue()
    buf.close()
    return pdf_bytes
