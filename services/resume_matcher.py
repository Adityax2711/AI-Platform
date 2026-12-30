"""Explainable Resume-to-Job Description Matching & AI Explanation Engine.

Scoring Methodology (computed strictly in Python, NEVER by the LLM):
  Default configurable weights:
    - Required skills : 70%
    - Preferred skills: 20%
    - Relevant experience & project evidence: 10%

  If a job description has no preferred skills, the 20% preferred weight is
  redistributed proportionally across Required Skills (87.5%) and Experience/Projects (12.5%)
  so candidates are never unfairly penalized.

  Formula:
    Match Score = (Sum of weighted requirement scores / Sum of applicable weights) * 100
"""

import json
from typing import Any, Dict, List, Optional

from services.ai_provider import AIProviderError, generate_structured_json
from services.candidate_schema import (
    MatchAIExplanation,
    MatchAnalysis,
    MatchCriteriaItem,
    MissingSkillFinding,
)
from services.skill_matcher import evaluate_skill_requirements, normalize_skill

DEFAULT_SCORING_WEIGHTS = {
    "required_skills": 0.70,
    "preferred_skills": 0.20,
    "experience_projects": 0.10,
}

EXPLANATION_SYSTEM_PROMPT = """You are a grounded recruitment analyst explaining Python-calculated resume-to-job matching results.

CRITICAL RULES:
1. Explain ONLY the actual structured data inside <MATCH_CONTEXT> tags.
2. NEVER change, override, or contradict the Python-calculated match score or skill statuses.
3. NEVER invent missing skills, work experience, years of experience, certifications, or projects.
4. NEVER claim that an unmentioned skill is definitely absent from the candidate's actual abilities—always phrase gaps strictly as "not demonstrated in the uploaded resume" or "not verifiable from the resume".
5. Return concise, practical bullet lists for:
   - strengths: concrete candidate strengths backed by matched skills, projects, or experience
   - main_skill_gaps: highest-priority missing or partially demonstrated requirements
   - relevant_projects: candidate projects that align with the target role (only projects actually listed)
   - weak_sections: sections that are missing, brief, or lack clear supporting evidence
   - recommendations: actionable ways to improve resume relevance using genuine candidate work
   - confirmation_questions: questions a recruiter or candidate should confirm (e.g., whether unmentioned skills were used but omitted)
5. Return strictly valid JSON matching the requested schema."""


def _evaluate_experience_and_projects(
    candidate: Dict[str, Any],
    job_profile: Dict[str, Any],
    skill_results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Phase 6: Deterministic evaluation of experience, internships, projects, and education."""
    work_exp = candidate.get("work_experience") or []
    internships = candidate.get("internships") or []
    projects = candidate.get("projects") or []
    education = candidate.get("education") or []
    exp_years = candidate.get("experience_years")

    jd_skills_canon = {
        normalize_skill(r["requirement"])
        for r in skill_results
        if r.get("category") != "soft"
    }

    # Project relevance
    relevant_projects: List[Dict[str, Any]] = []
    weak_projects: List[str] = []
    for proj in projects:
        name = proj.get("name") or "Untitled Project"
        desc = (proj.get("description") or "").strip()
        techs = proj.get("technologies") or []
        blob = f"{name} {desc} {' '.join(techs)}".lower()
        matched_techs = [
            r["requirement"]
            for r in skill_results
            if r.get("category") != "soft" and normalize_skill(r["requirement"]) in blob
        ]
        if matched_techs:
            relevant_projects.append({
                "name": name,
                "matched_technologies": matched_techs[:6],
                "has_sufficient_detail": len(desc) >= 45,
            })
        if len(desc) < 45:
            weak_projects.append(f"{name}: description is brief and could explain technical contributions more clearly.")

    # Internship & full-time experience relevance (never conflate academic projects with work exp)
    work_relevant_count = 0
    for w in work_exp:
        blob = f"{w.get('role') or ''} {' '.join(w.get('responsibilities') or [])}".lower()
        if any(tok in blob for tok in jd_skills_canon if len(tok) > 1):
            work_relevant_count += 1

    intern_relevant_count = 0
    for i in internships:
        blob = f"{i.get('role') or ''} {' '.join(i.get('responsibilities') or [])}".lower()
        if any(tok in blob for tok in jd_skills_canon if len(tok) > 1):
            intern_relevant_count += 1

    # Education requirement check
    jd_edu_reqs = job_profile.get("education_requirements") or []
    edu_blob = " ".join(
        f"{e.get('degree') or ''} {e.get('specialization') or ''} {e.get('institution') or ''}"
        for e in education
    ).lower()
    if not jd_edu_reqs:
        edu_status = "not_specified_in_jd"
    elif education and any(
        any(tok in edu_blob for tok in req.lower().split() if len(tok) >= 3)
        for req in jd_edu_reqs
    ):
        edu_status = "demonstrated"
    elif education:
        edu_status = "unverified"
    else:
        edu_status = "missing_from_resume"

    # Compute 0.0–1.0 evidence ratio for the 10% experience/project component
    ev_points = 0.0
    if work_relevant_count > 0:
        ev_points += 0.55
    elif work_exp:
        ev_points += 0.35
    elif intern_relevant_count > 0:
        ev_points += 0.40
    elif internships:
        ev_points += 0.25

    if relevant_projects:
        ev_points += min(0.45, 0.20 * len(relevant_projects))
    elif projects:
        ev_points += 0.15

    if edu_status == "demonstrated":
        ev_points += 0.10

    ev_ratio = min(1.0, round(ev_points, 3))

    unknown_or_unverified: List[str] = []
    if exp_years is None:
        unknown_or_unverified.append("Total years of professional experience is not explicitly stated in the resume.")
    if not work_exp and not internships:
        unknown_or_unverified.append("No full-time employment or internship history is listed.")
    if edu_status == "unverified":
        unknown_or_unverified.append("Education alignment with job requirements could not be automatically verified.")

    if work_exp:
        exp_summary = (
            f"{len(work_exp)} professional role(s) listed"
            + (f" ({exp_years} years total)" if exp_years is not None else "")
            + f"; {work_relevant_count} show direct role-technology overlap."
        )
    elif internships:
        exp_summary = (
            f"No full-time employment listed; {len(internships)} internship(s) found "
            f"({intern_relevant_count} aligned with target technologies). Academic projects are not counted as work experience."
        )
    else:
        exp_summary = (
            "No full-time work experience or internships listed. "
            "Evaluation relies strictly on projects, skills, and education (academic projects are not counted as professional experience)."
        )

    return {
        "evidence_ratio": ev_ratio,
        "experience_analysis": {
            "experience_years": exp_years,
            "full_time_roles_count": len(work_exp),
            "relevant_full_time_roles": work_relevant_count,
            "internships_count": len(internships),
            "relevant_internships": intern_relevant_count,
            "jd_experience_requirement": job_profile.get("experience_requirements"),
            "education_status": edu_status,
            "summary": exp_summary,
            "unverified_items": unknown_or_unverified,
        },
        "project_analysis": {
            "total_projects": len(projects),
            "relevant_projects": relevant_projects,
            "weak_project_descriptions": weak_projects,
        },
    }


def _generate_ai_explanation(
    candidate: Dict[str, Any],
    job_profile: Dict[str, Any],
    match_summary: Dict[str, Any],
) -> tuple[Optional[Dict[str, Any]], bool]:
    """Phase 7: Generate grounded AI explanations without changing the Python score.

    Returns (explanation_dict_or_None, ai_available_bool).
    """
    context = {
        "job_requirements": job_profile,
        "candidate_summary": {
            "candidate_name": candidate.get("candidate_name"),
            "education": candidate.get("education", []),
            "experience_years": candidate.get("experience_years"),
            "work_experience": candidate.get("work_experience", []),
            "internships": candidate.get("internships", []),
            "projects": candidate.get("projects", []),
            "technical_skills": candidate.get("technical_skills", {}),
        },
        "python_matching_results": match_summary,
    }
    user_prompt = (
        "Explain these Python-calculated resume-to-job matching results without changing the score.\n"
        "<MATCH_CONTEXT>\n"
        f"{json.dumps(context, ensure_ascii=False)}\n"
        "</MATCH_CONTEXT>"
    )
    try:
        explanation, _provider = generate_structured_json(
            system_prompt=EXPLANATION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=MatchAIExplanation,
            temperature=0.1,
        )
        return explanation, True
    except AIProviderError:
        return None, False


def run_full_job_match(
    candidate: Dict[str, Any],
    job_profile: Dict[str, Any],
    resume_text: str = "",
    include_ai_explanation: bool = True,
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Execute complete Phase 4–7 Python matching + optional Gemini AI explanations."""
    w_cfg = {**DEFAULT_SCORING_WEIGHTS, **(weights or {})}
    skill_results = evaluate_skill_requirements(candidate, job_profile, resume_text)

    req_items = [r for r in skill_results if r["importance"] == "required"]
    pref_items = [r for r in skill_results if r["importance"] == "preferred"]

    exp_proj = _evaluate_experience_and_projects(candidate, job_profile, skill_results)
    exp_ratio = exp_proj["evidence_ratio"]

    # Dynamic weight calculation & redistribution if required or preferred skills are absent
    applicable_weights: Dict[str, float] = {}
    component_ratios: Dict[str, float] = {}

    if req_items:
        applicable_weights["required_skills"] = w_cfg["required_skills"]
        component_ratios["required_skills"] = sum(r["credit"] for r in req_items) / len(req_items)
    if pref_items:
        applicable_weights["preferred_skills"] = w_cfg["preferred_skills"]
        component_ratios["preferred_skills"] = sum(r["credit"] for r in pref_items) / len(pref_items)

    applicable_weights["experience_projects"] = w_cfg["experience_projects"]
    component_ratios["experience_projects"] = exp_ratio

    total_applicable_weight = sum(applicable_weights.values()) or 1.0
    weighted_sum = sum(
        component_ratios[k] * applicable_weights[k] for k in applicable_weights
    )
    match_score = max(0, min(100, round((weighted_sum / total_applicable_weight) * 100)))

    effective_weights_pct = {
        k: round((v / total_applicable_weight) * 100, 1)
        for k, v in applicable_weights.items()
    }

    matched_skills = [r for r in skill_results if r["status"] == "exact"]
    partially_matched_skills = [r for r in skill_results if r["status"] in ("partial", "related")]
    not_demonstrated_skills = [r for r in skill_results if r["status"] == "not_demonstrated"]

    scoring_breakdown = {
        "formula": "(Sum of weighted requirement scores / Sum of applicable requirement weights) * 100",
        "score_type": "resume_job_alignment",
        "disclaimer": (
            "This score represents transparent resume-to-job evidence alignment computed in Python. "
            "It is not a hiring probability, candidate quality rating, or guaranteed ATS score."
        ),
        "weight_redistributed": len(pref_items) == 0,
        "components": {
            "required_skills": {
                "effective_weight_pct": effective_weights_pct.get("required_skills", 0.0),
                "component_score_pct": round(component_ratios.get("required_skills", 0.0) * 100),
                "total_count": len(req_items),
                "exact_count": sum(1 for r in req_items if r["status"] == "exact"),
                "partial_or_related_count": sum(1 for r in req_items if r["status"] in ("partial", "related")),
            },
            "preferred_skills": {
                "effective_weight_pct": effective_weights_pct.get("preferred_skills", 0.0),
                "component_score_pct": round(component_ratios.get("preferred_skills", 0.0) * 100) if pref_items else None,
                "total_count": len(pref_items),
                "exact_count": sum(1 for r in pref_items if r["status"] == "exact"),
                "partial_or_related_count": sum(1 for r in pref_items if r["status"] in ("partial", "related")),
            },
            "experience_projects": {
                "effective_weight_pct": effective_weights_pct.get("experience_projects", 0.0),
                "component_score_pct": round(exp_ratio * 100),
            },
        },
    }

    # Phase 7: Grounded AI explanation layer (gracefully degrades if AI unavailable)
    ai_explanation = None
    ai_available = False
    if include_ai_explanation:
        ai_explanation, ai_available = _generate_ai_explanation(
            candidate=candidate,
            job_profile=job_profile,
            match_summary={
                "match_score": match_score,
                "matched_skills": [s["requirement"] for s in matched_skills],
                "partially_matched_skills": [
                    {"skill": s["requirement"], "status": s["status"], "explanation": s["explanation"]}
                    for s in partially_matched_skills
                ],
                "not_demonstrated_skills": [
                    {"skill": s["requirement"], "importance": s["importance"]}
                    for s in not_demonstrated_skills
                ],
                "experience_analysis": exp_proj["experience_analysis"],
                "project_analysis": exp_proj["project_analysis"],
            },
        )

    # Deterministic fallback lists if AI explanation layer is unavailable
    strengths = (
        ai_explanation["strengths"]
        if ai_explanation
        else (
            [f"Demonstrated exact alignment on: {', '.join(s['requirement'] for s in matched_skills[:6])}."]
            if matched_skills
            else ["Candidate resume was parsed cleanly; expand project descriptions to surface direct skill evidence."]
        )
    )
    main_skill_gaps = (
        ai_explanation["main_skill_gaps"]
        if ai_explanation
        else [f"{s['requirement']} ({s['importance']}): {s['explanation']}" for s in not_demonstrated_skills[:6]]
    )
    recommendations = (
        ai_explanation["recommendations"]
        if ai_explanation
        else (
            [
                f"Add concrete project or work examples demonstrating '{s['requirement']}' if you have used it."
                for s in partially_matched_skills[:3]
            ]
            + exp_proj["project_analysis"]["weak_project_descriptions"][:2]
        )
    )
    confirmation_questions = (
        ai_explanation["confirmation_questions"]
        if ai_explanation
        else [
            f"Do you have hands-on experience with {s['requirement']} that was omitted from this resume?"
            for s in not_demonstrated_skills
            if s["importance"] == "required"
        ][:4]
    )
    weak_sections = (
        ai_explanation["weak_sections"]
        if ai_explanation
        else exp_proj["experience_analysis"]["unverified_items"] + exp_proj["project_analysis"]["weak_project_descriptions"]
    )

    return {
        "job_title": job_profile.get("job_title") or "Target Role",
        "company_name": job_profile.get("company_name"),
        "match_score": match_score,
        "score_type": "resume_job_alignment",
        "ai_explanation_available": ai_available,
        "job_requirements": job_profile,
        "matched_skills": matched_skills,
        "partially_matched_skills": partially_matched_skills,
        "not_demonstrated_skills": not_demonstrated_skills,
        "experience_analysis": exp_proj["experience_analysis"],
        "project_analysis": exp_proj["project_analysis"],
        "strengths": strengths,
        "main_skill_gaps": main_skill_gaps,
        "weak_sections": weak_sections,
        "recommendations": recommendations,
        "confirmation_questions": confirmation_questions,
        "scoring_breakdown": scoring_breakdown,
    }


def match_resume_to_job(
    candidate: Dict[str, Any],
    job_profile: Dict[str, Any],
    resume_text: str = "",
) -> Dict[str, Any]:
    """Backward-compatible wrapper for /api/resume/analyze (Phase 2A contract)."""
    full = run_full_job_match(
        candidate=candidate,
        job_profile=job_profile,
        resume_text=resume_text,
        include_ai_explanation=False,
    )
    comps = full["scoring_breakdown"]["components"]
    criteria: List[MatchCriteriaItem] = []

    if comps["required_skills"]["total_count"] > 0:
        criteria.append(
            MatchCriteriaItem(
                criterion="Required Skills Evidence",
                score=comps["required_skills"]["component_score_pct"],
                weight_pct=round(comps["required_skills"]["effective_weight_pct"]),
                note=f"{comps['required_skills']['exact_count']} exact, {comps['required_skills']['partial_or_related_count']} partial/related of {comps['required_skills']['total_count']}.",
            )
        )
    if comps["preferred_skills"]["total_count"] > 0:
        criteria.append(
            MatchCriteriaItem(
                criterion="Preferred Skills Alignment",
                score=comps["preferred_skills"]["component_score_pct"] or 0,
                weight_pct=round(comps["preferred_skills"]["effective_weight_pct"]),
                note=f"{comps['preferred_skills']['exact_count']} exact, {comps['preferred_skills']['partial_or_related_count']} partial/related of {comps['preferred_skills']['total_count']}.",
            )
        )
    criteria.append(
        MatchCriteriaItem(
            criterion="Experience & Project Evidence",
            score=comps["experience_projects"]["component_score_pct"],
            weight_pct=round(comps["experience_projects"]["effective_weight_pct"]),
            note=full["experience_analysis"]["summary"],
        )
    )

    missing_findings: List[MissingSkillFinding] = []
    for item in full["partially_matched_skills"]:
        missing_findings.append(
            MissingSkillFinding(
                skill=item["requirement"],
                status="not_clearly_demonstrated",
                explanation=item["explanation"],
            )
        )
    for item in full["not_demonstrated_skills"]:
        status = "not_verifiable" if item["category"] == "soft" else "absent"
        missing_findings.append(
            MissingSkillFinding(
                skill=item["requirement"],
                status=status,
                explanation=item["explanation"],
            )
        )

    score = full["match_score"]
    band = (
        "Strong Evidence Alignment" if score >= 75
        else "Moderate Evidence Alignment" if score >= 50
        else "Early / Developing Alignment"
    )

    analysis = MatchAnalysis(
        explainable_match_score=score,
        match_band=band,
        criteria_breakdown=criteria,
        relevant_skills_found=[s["requirement"] for s in full["matched_skills"]],
        missing_skills=missing_findings,
        relevant_projects=[
            f"{p['name']} ({', '.join(p['matched_technologies'])})"
            for p in full["project_analysis"]["relevant_projects"]
        ],
        experience_relevance=full["experience_analysis"]["summary"],
        missing_sections=full["experience_analysis"]["unverified_items"],
        weak_descriptions=full["project_analysis"]["weak_project_descriptions"],
        keyword_recommendations=[
            s["requirement"] for s in full["not_demonstrated_skills"] if s["category"] != "soft"
        ][:10],
    )
    return analysis.model_dump()
