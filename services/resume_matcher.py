"""Explainable Resume-to-Job Description Matcher.

Computes transparent, rule-based alignment criteria from validated CandidateProfile
and JobDescriptionProfile data. Never claims a guaranteed ATS score or hiring outcome.
"""

import re
from typing import Any, Dict, List, Set

from services.candidate_schema import MatchAnalysis, MatchCriteriaItem, MissingSkillFinding

_NON_VERIFIABLE_HINTS = (
    "communication",
    "leadership",
    "teamwork",
    "collaboration",
    "problem solving",
    "problem-solving",
    "critical thinking",
    "self-starter",
    "fast learner",
    "agile mindset",
    "ownership",
    "stakeholder",
    "mentoring",
    "interpersonal",
    "adaptability",
    "time management",
    "passion",
    "culture fit",
    "attention to detail",
)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _token_present(term: str, haystack_lower: str) -> bool:
    t = _norm(term)
    if not t:
        return False
    # For very short tokens like C, R, Go, require word boundaries
    if len(t) <= 2:
        return re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", haystack_lower) is not None
    return t in haystack_lower


def _collect_candidate_skills(candidate: Dict[str, Any]) -> List[str]:
    skills_obj = candidate.get("technical_skills") or {}
    collected: List[str] = []
    for key in ("programming_languages", "frameworks", "databases", "cloud", "ai_ml", "tools", "other"):
        items = skills_obj.get(key) or []
        if isinstance(items, list):
            collected.extend(str(x).strip() for x in items if x)
    return collected


def _build_evidence_corpus(candidate: Dict[str, Any]) -> str:
    """Text from work experience, internships, and projects where skills are actually demonstrated."""
    parts: List[str] = []
    for w in candidate.get("work_experience") or []:
        parts.append(str(w.get("role") or ""))
        parts.append(str(w.get("company") or ""))
        parts.extend(str(r) for r in (w.get("responsibilities") or []))
    for i in candidate.get("internships") or []:
        parts.append(str(i.get("role") or ""))
        parts.append(str(i.get("company") or ""))
        parts.extend(str(r) for r in (i.get("responsibilities") or []))
    for p in candidate.get("projects") or []:
        parts.append(str(p.get("name") or ""))
        parts.append(str(p.get("description") or ""))
        parts.extend(str(t) for t in (p.get("technologies") or []))
    return _norm(" ".join(parts))


def _is_non_verifiable_skill(skill: str) -> bool:
    low = _norm(skill)
    return any(hint in low for hint in _NON_VERIFIABLE_HINTS)


def match_resume_to_job(
    candidate: Dict[str, Any],
    job_profile: Dict[str, Any],
    resume_text: str = "",
) -> Dict[str, Any]:
    """Compare structured candidate evidence against structured job requirements."""
    candidate_skills = _collect_candidate_skills(candidate)
    skills_lower_set: Set[str] = {_norm(s) for s in candidate_skills}
    skills_corpus = _norm(" ".join(candidate_skills))
    evidence_corpus = _build_evidence_corpus(candidate)
    full_corpus = _norm(f"{resume_text} {skills_corpus} {evidence_corpus}")

    required_skills: List[str] = list(job_profile.get("required_skills") or [])
    preferred_skills: List[str] = list(job_profile.get("preferred_skills") or [])
    technologies: List[str] = list(job_profile.get("technologies") or [])
    keywords: List[str] = list(job_profile.get("keywords") or [])

    # Merge technologies into required/preferred lookup without duplicating
    seen_req = {_norm(s) for s in required_skills}
    for tech in technologies:
        if _norm(tech) not in seen_req and _norm(tech) not in {_norm(s) for s in preferred_skills}:
            required_skills.append(tech)
            seen_req.add(_norm(tech))

    relevant_skills_found: List[str] = []
    missing_skills: List[MissingSkillFinding] = []
    seen_found: Set[str] = set()
    seen_missing: Set[str] = set()

    req_demonstrated = 0
    req_listed_only = 0

    for skill in required_skills:
        low = _norm(skill)
        if not low:
            continue
        in_evidence = _token_present(skill, evidence_corpus)
        in_skills = low in skills_lower_set or _token_present(skill, skills_corpus)
        in_full = _token_present(skill, full_corpus)

        if in_evidence:
            req_demonstrated += 1
            if low not in seen_found:
                seen_found.add(low)
                relevant_skills_found.append(skill)
        elif in_skills or in_full:
            req_listed_only += 1
            if low not in seen_found:
                seen_found.add(low)
                relevant_skills_found.append(skill)
            if low not in seen_missing:
                seen_missing.add(low)
                missing_skills.append(
                    MissingSkillFinding(
                        skill=skill,
                        status="not_clearly_demonstrated",
                        explanation=(
                            f"'{skill}' appears in the resume, but is not clearly demonstrated "
                            "in project or work experience descriptions."
                        ),
                    )
                )
        else:
            if low not in seen_missing:
                seen_missing.add(low)
                if _is_non_verifiable_skill(skill):
                    missing_skills.append(
                        MissingSkillFinding(
                            skill=skill,
                            status="not_verifiable",
                            explanation=(
                                f"'{skill}' is a qualitative or contextual competency that cannot be "
                                "verified solely from the resume text."
                            ),
                        )
                    )
                else:
                    missing_skills.append(
                        MissingSkillFinding(
                            skill=skill,
                            status="absent",
                            explanation=(
                                f"'{skill}' was not mentioned in the resume text. This does not confirm "
                                "the candidate lacks the skill, only that no evidence appears in this resume."
                            ),
                        )
                    )

    # Check preferred skills
    pref_matched = 0
    for skill in preferred_skills:
        low = _norm(skill)
        if not low:
            continue
        if _token_present(skill, full_corpus):
            pref_matched += 1
            if low not in seen_found:
                seen_found.add(low)
                relevant_skills_found.append(skill)
        elif low not in seen_missing:
            seen_missing.add(low)
            status = "not_verifiable" if _is_non_verifiable_skill(skill) else "absent"
            explanation = (
                f"Preferred competency '{skill}' cannot be verified from the resume text."
                if status == "not_verifiable"
                else f"Preferred skill '{skill}' was not found in the uploaded resume."
            )
            missing_skills.append(
                MissingSkillFinding(skill=skill, status=status, explanation=explanation)
            )

    # Relevant projects
    all_jd_terms = list(dict.fromkeys(required_skills + preferred_skills + technologies + keywords))
    relevant_projects: List[str] = []
    projects = candidate.get("projects") or []
    for proj in projects:
        proj_blob = _norm(
            f"{proj.get('name') or ''} {proj.get('description') or ''} "
            f"{' '.join(proj.get('technologies') or [])}"
        )
        matched_terms = [t for t in all_jd_terms if _token_present(t, proj_blob)]
        if matched_terms:
            name = proj.get("name") or "Untitled Project"
            relevant_projects.append(
                f"{name} (aligns with: {', '.join(matched_terms[:4])})"
            )

    # Experience relevance
    work_exp = candidate.get("work_experience") or []
    internships = candidate.get("internships") or []
    exp_years = candidate.get("experience_years")
    jd_exp_req = job_profile.get("experience_requirements")

    if work_exp:
        exp_note = (
            f"Candidate lists {len(work_exp)} professional role(s)"
            + (f" ({exp_years} years total)" if exp_years is not None else "")
            + (f" compared to JD requirement: {jd_exp_req}." if jd_exp_req else ".")
        )
    elif internships:
        exp_note = (
            f"No full-time work experience listed; {len(internships)} internship(s) found."
            + (f" JD notes: {jd_exp_req}." if jd_exp_req else "")
        )
    else:
        exp_note = (
            "No full-time employment or internships found in the resume; "
            "role relevance relies on projects, skills, and education."
        )

    # Missing resume sections
    missing_sections: List[str] = []
    contact = candidate.get("contact") or {}
    if not contact.get("email"):
        missing_sections.append("Contact Email")
    if not contact.get("linkedin") and not contact.get("github") and not contact.get("portfolio"):
        missing_sections.append("Professional Profile Links (LinkedIn / GitHub / Portfolio)")
    if not candidate.get("education"):
        missing_sections.append("Education")
    if not work_exp and not internships:
        missing_sections.append("Work Experience or Internships")
    if not projects:
        missing_sections.append("Projects")

    # Weak or unclear descriptions
    weak_descriptions: List[str] = []
    for w in work_exp:
        resps = w.get("responsibilities") or []
        role_label = w.get("role") or w.get("company") or "Work Experience entry"
        if not resps:
            weak_descriptions.append(f"{role_label}: no responsibilities or outcomes described.")
        elif all(len(str(r)) < 45 for r in resps):
            weak_descriptions.append(f"{role_label}: bullet points are very brief and lack technical context.")
    for p in projects:
        desc = (p.get("description") or "").strip()
        pname = p.get("name") or "Project"
        if not desc:
            weak_descriptions.append(f"{pname}: missing project description.")
        elif len(desc) < 45:
            weak_descriptions.append(f"{pname}: description is brief; consider clarifying your technical role.")

    # Keyword recommendations (missing JD keywords not in full corpus)
    keyword_recommendations: List[str] = []
    for kw in keywords + required_skills:
        if _norm(kw) and not _token_present(kw, full_corpus):
            if kw not in keyword_recommendations and not _is_non_verifiable_skill(kw):
                keyword_recommendations.append(kw)
    keyword_recommendations = keyword_recommendations[:10]

    # Transparent weighted criteria scoring (strictly explainable)
    if required_skills:
        req_score = round(((req_demonstrated + 0.6 * req_listed_only) / len(required_skills)) * 100)
    else:
        req_score = 50

    if preferred_skills:
        pref_score = round((pref_matched / len(preferred_skills)) * 100)
    else:
        pref_score = req_score

    proj_exp_score = 0
    if work_exp:
        proj_exp_score += 55
    elif internships:
        proj_exp_score += 35
    if relevant_projects:
        proj_exp_score += min(45, len(relevant_projects) * 20)
    elif projects:
        proj_exp_score += 20
    proj_exp_score = min(100, proj_exp_score)

    clarity_score = max(20, 100 - (len(missing_sections) * 14) - (len(weak_descriptions) * 10))

    overall = round(
        req_score * 0.45 + pref_score * 0.20 + proj_exp_score * 0.20 + clarity_score * 0.15
    )
    overall = max(0, min(100, overall))

    if overall >= 75:
        band = "Strong Evidence Alignment"
    elif overall >= 50:
        band = "Moderate Evidence Alignment"
    else:
        band = "Early / Developing Alignment"

    criteria = [
        MatchCriteriaItem(
            criterion="Required Skills Evidence",
            score=req_score,
            weight_pct=45,
            note=f"{req_demonstrated} demonstrated in experience/projects, {req_listed_only} listed only, out of {len(required_skills)} required.",
        ),
        MatchCriteriaItem(
            criterion="Preferred Skills Alignment",
            score=pref_score,
            weight_pct=20,
            note=f"{pref_matched} of {len(preferred_skills)} preferred skills found in resume." if preferred_skills else "No separate preferred skills listed in JD.",
        ),
        MatchCriteriaItem(
            criterion="Experience & Project Relevance",
            score=proj_exp_score,
            weight_pct=20,
            note=f"{len(relevant_projects)} relevant project(s) and {len(work_exp)} full-time role(s) identified.",
        ),
        MatchCriteriaItem(
            criterion="Resume Completeness & Clarity",
            score=clarity_score,
            weight_pct=15,
            note=f"{len(missing_sections)} missing section(s), {len(weak_descriptions)} brief/unclear description(s).",
        ),
    ]

    analysis = MatchAnalysis(
        explainable_match_score=overall,
        match_band=band,
        criteria_breakdown=criteria,
        relevant_skills_found=relevant_skills_found,
        missing_skills=missing_skills,
        relevant_projects=relevant_projects,
        experience_relevance=exp_note,
        missing_sections=missing_sections,
        weak_descriptions=weak_descriptions,
        keyword_recommendations=keyword_recommendations,
    )
    return analysis.model_dump()
