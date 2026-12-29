"""Recruiter-ready PDF Resume Generator powered by ReportLab Platypus.

Supports 3 clean templates:
  1. modern       — Modern Professional (navy & subtle violet accents)
  2. minimal_ats  — Minimal ATS-Friendly (pure monochrome single-column)
  3. technical    — Technical Developer (skills-first, monospace dates, project-forward)

Guarantees selectable text, clean multi-page pagination, zero overlapping text,
and safe XML escaping of candidate-approved content.
"""

import io
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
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

from services.candidate_schema import ApprovedResumePayload


def _esc(val: Any) -> str:
    if val is None:
        return ""
    return escape(str(val).strip())


def _get_theme(template: str) -> Dict[str, Any]:
    if template == "minimal_ats":
        return {
            "primary": colors.HexColor("#111111"),
            "accent": colors.HexColor("#222222"),
            "muted": colors.HexColor("#4B5563"),
            "rule": colors.HexColor("#CBD5E1"),
            "font_body": "Times-Roman",
            "font_bold": "Times-Bold",
            "font_italic": "Times-Italic",
            "font_date": "Times-Roman",
            "header_align": TA_CENTER,
            "skills_first": False,
        }
    if template == "technical":
        return {
            "primary": colors.HexColor("#1E293B"),
            "accent": colors.HexColor("#3B5BDB"),
            "muted": colors.HexColor("#475569"),
            "rule": colors.HexColor("#94A3B8"),
            "font_body": "Helvetica",
            "font_bold": "Helvetica-Bold",
            "font_italic": "Helvetica-Oblique",
            "font_date": "Courier",
            "header_align": TA_LEFT,
            "skills_first": True,
        }
    # Default: modern
    return {
        "primary": colors.HexColor("#253858"),
        "accent": colors.HexColor("#6D56C8"),
        "muted": colors.HexColor("#526484"),
        "rule": colors.HexColor("#B9A7FF"),
        "font_body": "Helvetica",
        "font_bold": "Helvetica-Bold",
        "font_italic": "Helvetica-Oblique",
        "font_date": "Helvetica",
        "header_align": TA_LEFT,
        "skills_first": False,
    }


def _build_styles(theme: Dict[str, Any]) -> Dict[str, ParagraphStyle]:
    return {
        "name": ParagraphStyle(
            "ResumeName",
            fontName=theme["font_bold"],
            fontSize=19,
            leading=23,
            textColor=theme["primary"],
            alignment=theme["header_align"],
            spaceAfter=3,
        ),
        "target_role": ParagraphStyle(
            "TargetRole",
            fontName=theme["font_bold"],
            fontSize=10.5,
            leading=14,
            textColor=theme["accent"],
            alignment=theme["header_align"],
            spaceAfter=4,
        ),
        "contact": ParagraphStyle(
            "ContactLine",
            fontName=theme["font_body"],
            fontSize=9,
            leading=13,
            textColor=theme["muted"],
            alignment=theme["header_align"],
            spaceAfter=8,
        ),
        "section_heading": ParagraphStyle(
            "SectionHeading",
            fontName=theme["font_bold"],
            fontSize=10.5,
            leading=14,
            textColor=theme["accent"],
            spaceBefore=10,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "BodyText",
            fontName=theme["font_body"],
            fontSize=9.5,
            leading=13.5,
            textColor=theme["primary"],
            spaceAfter=4,
        ),
        "item_title": ParagraphStyle(
            "ItemTitle",
            fontName=theme["font_bold"],
            fontSize=10,
            leading=13.5,
            textColor=theme["primary"],
        ),
        "item_sub": ParagraphStyle(
            "ItemSub",
            fontName=theme["font_italic"],
            fontSize=9,
            leading=12.5,
            textColor=theme["muted"],
            spaceAfter=2,
        ),
        "item_date": ParagraphStyle(
            "ItemDate",
            fontName=theme["font_date"],
            fontSize=8.5,
            leading=12.5,
            textColor=theme["muted"],
            alignment=TA_RIGHT,
        ),
        "bullet": ParagraphStyle(
            "BulletItem",
            fontName=theme["font_body"],
            fontSize=9.2,
            leading=13,
            textColor=theme["primary"],
            leftIndent=12,
            firstLineIndent=-8,
            spaceAfter=2.5,
        ),
        "skill_row": ParagraphStyle(
            "SkillRow",
            fontName=theme["font_body"],
            fontSize=9.2,
            leading=13,
            textColor=theme["primary"],
            spaceAfter=2.5,
        ),
    }


def _add_section_header(story: List[Any], title: str, styles: Dict[str, ParagraphStyle], theme: Dict[str, Any]) -> None:
    story.append(Paragraph(_esc(title.upper()), styles["section_heading"]))
    story.append(
        HRFlowable(
            width="100%",
            thickness=0.8,
            color=theme["rule"],
            spaceBefore=0,
            spaceAfter=6,
        )
    )


def _two_col_row(left_html: str, right_text: str, styles: Dict[str, ParagraphStyle], usable_w: float) -> Table:
    tbl = Table(
        [[Paragraph(left_html, styles["item_title"]), Paragraph(_esc(right_text), styles["item_date"])]],
        colWidths=[usable_w * 0.74, usable_w * 0.26],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    return tbl


def _append_skills_section(
    story: List[Any],
    skills: Dict[str, List[str]],
    styles: Dict[str, ParagraphStyle],
    theme: Dict[str, Any],
) -> None:
    groups = [
        ("Programming Languages", skills.get("programming_languages") or []),
        ("Frameworks", skills.get("frameworks") or []),
        ("Databases", skills.get("databases") or []),
        ("Cloud & DevOps", skills.get("cloud") or []),
        ("AI / Machine Learning", skills.get("ai_ml") or []),
        ("Tools", skills.get("tools") or []),
        ("Other Skills", skills.get("other") or []),
    ]
    non_empty = [(label, vals) for label, vals in groups if vals]
    if not non_empty:
        return

    _add_section_header(story, "Technical Skills", styles, theme)
    for label, vals in non_empty:
        joined = ", ".join(_esc(v) for v in vals)
        story.append(Paragraph(f"<b>{_esc(label)}:</b> {joined}", styles["skill_row"]))


def _append_experience_section(
    story: List[Any],
    title: str,
    entries: List[Dict[str, Any]],
    styles: Dict[str, ParagraphStyle],
    theme: Dict[str, Any],
    usable_w: float,
) -> None:
    if not entries:
        return
    _add_section_header(story, title, styles, theme)
    for item in entries:
        block: List[Any] = []
        role = item.get("role") or "Role"
        company = item.get("company") or ""
        duration = item.get("duration") or ""
        header_html = _esc(role) + (f"  —  {_esc(company)}" if company else "")
        block.append(_two_col_row(header_html, duration, styles, usable_w))
        for resp in item.get("responsibilities") or []:
            block.append(Paragraph(f"&#8226;  {_esc(resp)}", styles["bullet"]))
        block.append(Spacer(1, 4))
        story.append(KeepTogether(block))


def _append_projects_section(
    story: List[Any],
    projects: List[Dict[str, Any]],
    styles: Dict[str, ParagraphStyle],
    theme: Dict[str, Any],
    usable_w: float,
) -> None:
    if not projects:
        return
    _add_section_header(story, "Projects", styles, theme)
    for proj in projects:
        block: List[Any] = []
        name = proj.get("name") or "Project"
        duration = proj.get("duration") or ""
        block.append(_two_col_row(_esc(name), duration, styles, usable_w))
        techs = proj.get("technologies") or []
        if techs:
            tech_str = ", ".join(_esc(t) for t in techs)
            block.append(Paragraph(f"Technologies: {tech_str}", styles["item_sub"]))
        desc = proj.get("description") or ""
        if desc:
            block.append(Paragraph(_esc(desc), styles["body"]))
        block.append(Spacer(1, 4))
        story.append(KeepTogether(block))


def _append_education_section(
    story: List[Any],
    education: List[Dict[str, Any]],
    styles: Dict[str, ParagraphStyle],
    theme: Dict[str, Any],
    usable_w: float,
) -> None:
    if not education:
        return
    _add_section_header(story, "Education", styles, theme)
    for edu in education:
        block: List[Any] = []
        degree = edu.get("degree") or "Degree"
        spec = edu.get("specialization") or ""
        title_html = _esc(degree) + (f" in {_esc(spec)}" if spec else "")
        grad_year = edu.get("graduation_year") or ""
        block.append(_two_col_row(title_html, grad_year, styles, usable_w))
        inst = edu.get("institution") or ""
        qual = edu.get("academic_qualifications") or ""
        sub_parts = [p for p in (inst, qual) if p]
        if sub_parts:
            block.append(Paragraph("  |  ".join(_esc(p) for p in sub_parts), styles["item_sub"]))
        block.append(Spacer(1, 3))
        story.append(KeepTogether(block))


def _append_certifications_section(
    story: List[Any],
    certifications: List[Dict[str, Any]],
    styles: Dict[str, ParagraphStyle],
    theme: Dict[str, Any],
    usable_w: float,
) -> None:
    if not certifications:
        return
    _add_section_header(story, "Certifications", styles, theme)
    for cert in certifications:
        name = cert.get("name") or "Certification"
        issuer = cert.get("issuer") or ""
        date = cert.get("date") or ""
        left_html = _esc(name) + (f"  —  {_esc(issuer)}" if issuer else "")
        story.append(_two_col_row(left_html, date, styles, usable_w))
        story.append(Spacer(1, 2))


def _append_list_section(
    story: List[Any],
    title: str,
    items: List[str],
    styles: Dict[str, ParagraphStyle],
    theme: Dict[str, Any],
) -> None:
    if not items:
        return
    _add_section_header(story, title, styles, theme)
    for item in items:
        story.append(Paragraph(f"&#8226;  {_esc(item)}", styles["bullet"]))


def generate_resume_pdf(resume_data: Dict[str, Any]) -> bytes:
    """Validate candidate-approved resume data and render a downloadable PDF via ReportLab."""
    validated = ApprovedResumePayload.model_validate(resume_data).model_dump()
    template = validated.get("template") or "modern"
    theme = _get_theme(template)
    styles = _build_styles(theme)

    buffer = io.BytesIO()
    margin_x = 0.65 * inch
    margin_y = 0.58 * inch
    usable_w = LETTER[0] - (2 * margin_x)

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=margin_y,
        bottomMargin=margin_y,
        title=f"{validated.get('candidate_name') or 'Candidate'} - Resume",
        author="HireAI Resume Assistant",
    )

    story: List[Any] = []

    # Header: Candidate Name, Optional Target Role, Contact Line
    candidate_name = validated.get("candidate_name") or "Candidate Name"
    story.append(Paragraph(_esc(candidate_name), styles["name"]))

    if validated.get("target_role"):
        story.append(Paragraph(_esc(validated["target_role"]), styles["target_role"]))

    contact = validated.get("contact") or {}
    contact_bits = [
        contact.get("email"),
        contact.get("phone"),
        contact.get("location"),
        contact.get("linkedin"),
        contact.get("github"),
        contact.get("portfolio"),
    ]
    contact_line = "  |  ".join(_esc(b) for b in contact_bits if b)
    if contact_line:
        story.append(Paragraph(contact_line, styles["contact"]))

    # Professional Summary
    if validated.get("professional_summary"):
        _add_section_header(story, "Professional Summary", styles, theme)
        story.append(Paragraph(_esc(validated["professional_summary"]), styles["body"]))

    # Section ordering adapts cleanly for Technical Developer vs Modern/ATS
    if theme["skills_first"]:
        _append_skills_section(story, validated.get("technical_skills") or {}, styles, theme)
        _append_experience_section(story, "Professional Experience", validated.get("work_experience") or [], styles, theme, usable_w)
        _append_experience_section(story, "Internships", validated.get("internships") or [], styles, theme, usable_w)
        _append_projects_section(story, validated.get("projects") or [], styles, theme, usable_w)
        _append_education_section(story, validated.get("education") or [], styles, theme, usable_w)
    else:
        _append_experience_section(story, "Professional Experience", validated.get("work_experience") or [], styles, theme, usable_w)
        _append_experience_section(story, "Internships", validated.get("internships") or [], styles, theme, usable_w)
        _append_projects_section(story, validated.get("projects") or [], styles, theme, usable_w)
        _append_skills_section(story, validated.get("technical_skills") or {}, styles, theme)
        _append_education_section(story, validated.get("education") or [], styles, theme, usable_w)

    _append_certifications_section(story, validated.get("certifications") or [], styles, theme, usable_w)
    _append_list_section(story, "Achievements", validated.get("achievements") or [], styles, theme)
    _append_list_section(story, "Publications", validated.get("publications") or [], styles, theme)
    _append_list_section(story, "Extracurricular Activities", validated.get("extracurriculars") or [], styles, theme)

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
