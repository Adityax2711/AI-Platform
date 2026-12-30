"""Deterministic Python Skill Normalization and Evidence-Based Matching Engine.

Handles:
  - Case normalization and canonical skill aliasing
  - Related-but-non-equivalent skill detection (e.g., MySQL <-> SQL/PostgreSQL,
    Flask <-> Django/FastAPI, AWS <-> GCP/Azure)
  - Separate evaluation of required vs preferred skills without double-counting
  - Evidence extraction from work experience, internships, projects, certifications, and skills list
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from services.candidate_schema import SkillMatchRequirement

# Canonical aliases: maps variant spellings to a canonical lowercase form
SKILL_ALIASES: Dict[str, str] = {
    "py": "python",
    "python3": "python",
    "python 3": "python",
    "js": "javascript",
    "ecmascript": "javascript",
    "ts": "typescript",
    "node": "node.js",
    "nodejs": "node.js",
    "node js": "node.js",
    "reactjs": "react",
    "react.js": "react",
    "nextjs": "next.js",
    "next js": "next.js",
    "vuejs": "vue",
    "vue.js": "vue",
    "postgres": "postgresql",
    "postgre": "postgresql",
    "mongo": "mongodb",
    "k8s": "kubernetes",
    "amazon web services": "aws",
    "google cloud": "gcp",
    "google cloud platform": "gcp",
    "microsoft azure": "azure",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "tf": "tensorflow",
    "ml": "machine learning",
    "dl": "deep learning",
    "nlp": "natural language processing",
    "rest": "rest apis",
    "rest api": "rest apis",
    "restful api": "rest apis",
    "restful apis": "rest apis",
    "rest api development": "rest apis",
    "cicd": "ci/cd",
    "ci cd": "ci/cd",
    "cpp": "c++",
    "csharp": "c#",
    "html5": "html",
    "css3": "css",
    "github": "git",
    "gitlab": "git",
}

# Related (non-equivalent) skill families: matching another member gives partial "related" credit,
# never automatic exact credit.
RELATED_FAMILIES: Dict[str, Tuple[str, Set[str]]] = {
    "relational_sql": (
        "relational SQL database experience",
        {"sql", "mysql", "postgresql", "sqlite", "mariadb", "sql server", "oracle", "pl/sql"},
    ),
    "python_web": (
        "Python web framework experience",
        {"flask", "django", "fastapi", "tornado", "starlette"},
    ),
    "cloud_platforms": (
        "cloud platform experience",
        {"aws", "gcp", "azure"},
    ),
    "frontend_frameworks": (
        "frontend JavaScript framework experience",
        {"react", "vue", "angular", "next.js", "svelte"},
    ),
    "ml_frameworks": (
        "machine learning framework experience",
        {"pytorch", "tensorflow", "keras", "scikit-learn", "xgboost", "lightgbm"},
    ),
    "container_orchestration": (
        "containerization / orchestration experience",
        {"docker", "kubernetes", "helm", "podman"},
    ),
    "nosql_stores": (
        "NoSQL / key-value database experience",
        {"mongodb", "redis", "dynamodb", "cassandra", "firestore"},
    ),
    "api_paradigms": (
        "API development experience",
        {"rest apis", "graphql", "grpc", "fastapi", "flask"},
    ),
}

DEFAULT_CREDITS = {
    "exact": 1.0,
    "partial": 0.60,
    "related": 0.50,
    "not_demonstrated": 0.0,
}


def normalize_skill(name: str) -> str:
    """Normalize whitespace, punctuation, and common aliases to canonical lowercase."""
    cleaned = re.sub(r"\s+", " ", (name or "").strip().lower())
    cleaned = cleaned.strip(".,;:/-")
    return SKILL_ALIASES.get(cleaned, cleaned)


_API_CONSUMPTION_HINTS = (
    "integrated",
    "integrating",
    "integration",
    "consumed",
    "consuming",
    "third-party",
    "third party",
    "external api",
    "called api",
    "calling api",
)

_API_DEVELOPMENT_HINTS = (
    "built",
    "build",
    "developed",
    "developing",
    "designed",
    "designing",
    "created",
    "implemented",
    "engineered",
    "architected",
    "authored",
    "endpoints",
    "backend api",
    "microservice",
)


def _contains_token(canonical_term: str, haystack_lower: str) -> bool:
    if not canonical_term or not haystack_lower:
        return False
    # Check both canonical term and any aliases pointing to it using strict word boundaries
    # so substrings like "sql" in "mysql" or "java" in "javascript" never produce false exact matches.
    variants = {canonical_term}
    for alias, target in SKILL_ALIASES.items():
        if target == canonical_term and len(alias) >= 2:
            variants.add(alias)

    for v in variants:
        pattern = rf"(?<![a-z0-9_]){re.escape(v)}(?![a-z0-9_])"
        if re.search(pattern, haystack_lower):
            return True
    return False


def _is_ambiguous_api_evidence(req_canon: str, matched_blobs: List[str]) -> bool:
    """Return True if requirement asks for REST/API development but evidence only shows API integration."""
    if req_canon != "rest apis":
        return False
    combined = " ".join(matched_blobs).lower()
    has_consumption = any(h in combined for h in _API_CONSUMPTION_HINTS)
    has_development = any(h in combined for h in _API_DEVELOPMENT_HINTS)
    return has_consumption and not has_development


def _collect_evidence_entries(candidate: Dict[str, Any]) -> Tuple[List[Tuple[str, str]], Set[str], Dict[str, str]]:
    """Return:
      - applied_entries: list of (source_label, lowercased_text) from work, internships, projects, certs
      - listed_skills_canonical: set of canonical skills explicitly listed in technical_skills
      - listed_skills_display: mapping canonical -> original display name
    """
    applied: List[Tuple[str, str]] = []

    for w in candidate.get("work_experience") or []:
        label = f"Experience: {w.get('role') or 'Role'}" + (f" at {w.get('company')}" if w.get("company") else "")
        blob = " ".join([
            str(w.get("role") or ""),
            str(w.get("company") or ""),
            " ".join(str(r) for r in (w.get("responsibilities") or [])),
        ]).lower()
        if blob.strip():
            applied.append((label, blob))

    for i in candidate.get("internships") or []:
        label = f"Internship: {i.get('role') or 'Intern'}" + (f" at {i.get('company')}" if i.get("company") else "")
        blob = " ".join([
            str(i.get("role") or ""),
            str(i.get("company") or ""),
            " ".join(str(r) for r in (i.get("responsibilities") or [])),
        ]).lower()
        if blob.strip():
            applied.append((label, blob))

    for p in candidate.get("projects") or []:
        label = f"Project: {p.get('name') or 'Untitled Project'}"
        blob = " ".join([
            str(p.get("name") or ""),
            str(p.get("description") or ""),
            " ".join(str(t) for t in (p.get("technologies") or [])),
        ]).lower()
        if blob.strip():
            applied.append((label, blob))

    for cert in candidate.get("certifications") or []:
        label = f"Certification: {cert.get('name') or 'Certification'}"
        blob = f"{cert.get('name') or ''} {cert.get('issuer') or ''}".lower()
        if blob.strip():
            applied.append((label, blob))

    listed_canonical: Set[str] = set()
    listed_display: Dict[str, str] = {}
    skills_obj = candidate.get("technical_skills") or {}
    for key in ("programming_languages", "frameworks", "databases", "cloud", "ai_ml", "tools", "other"):
        for raw_skill in skills_obj.get(key) or []:
            if not raw_skill:
                continue
            canon = normalize_skill(str(raw_skill))
            if canon:
                listed_canonical.add(canon)
                listed_display.setdefault(canon, str(raw_skill).strip())

    return applied, listed_canonical, listed_display


def _find_related_matches(
    req_canon: str,
    applied_entries: List[Tuple[str, str]],
    listed_canonical: Set[str],
    listed_display: Dict[str, str],
) -> Optional[Tuple[str, str, List[str]]]:
    """Find a related (non-equivalent) skill from the same family if evidenced in the resume."""
    for _fam_key, (family_desc, members) in RELATED_FAMILIES.items():
        if req_canon not in members:
            continue
        siblings = members - {req_canon}
        for sib in siblings:
            ev_sources = [lbl for lbl, blob in applied_entries if _contains_token(sib, blob)]
            if ev_sources:
                disp = listed_display.get(sib, sib.upper() if len(sib) <= 3 else sib.title())
                return disp, family_desc, ev_sources[:3]
            if sib in listed_canonical:
                disp = listed_display.get(sib, sib)
                return disp, family_desc, [f"Listed in Technical Skills ({disp})"]
    return None


def evaluate_skill_requirements(
    candidate: Dict[str, Any],
    job_profile: Dict[str, Any],
    resume_text: str = "",
    credits: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """Evaluate every required & preferred skill from job_profile against candidate evidence.

    Avoids double-counting overlapping requirements across required/preferred/technologies.
    """
    credit_cfg = {**DEFAULT_CREDITS, **(credits or {})}
    applied_entries, listed_canonical, listed_display = _collect_evidence_entries(candidate)
    resume_lower = (resume_text or "").lower()

    # Build deduplicated ordered list of (display_name, category, importance)
    ordered_reqs: List[Tuple[str, str, str]] = []
    seen_canon: Set[str] = set()

    def _add_req(raw_name: str, category: str, importance: str) -> None:
        canon = normalize_skill(raw_name)
        if not canon or canon in seen_canon:
            return
        seen_canon.add(canon)
        ordered_reqs.append((raw_name.strip(), category, importance))

    for s in job_profile.get("required_skills") or []:
        _add_req(s, "technical", "required")
    for s in job_profile.get("technologies") or []:
        # Only add standalone technologies if not already covered by preferred_skills
        if normalize_skill(s) not in {normalize_skill(p) for p in (job_profile.get("preferred_skills") or [])}:
            _add_req(s, "tool", "required")
    for s in job_profile.get("required_soft_skills") or []:
        _add_req(s, "soft", "required")
    for s in job_profile.get("preferred_skills") or []:
        _add_req(s, "technical", "preferred")
    for s in job_profile.get("preferred_soft_skills") or []:
        _add_req(s, "soft", "preferred")

    evaluated: List[Dict[str, Any]] = []

    for req_name, category, importance in ordered_reqs:
        req_canon = normalize_skill(req_name)
        matched_applied = [(lbl, blob) for lbl, blob in applied_entries if _contains_token(req_canon, blob)]
        applied_sources = [lbl for lbl, _blob in matched_applied]
        applied_blobs = [blob for _lbl, blob in matched_applied]
        in_listed = req_canon in listed_canonical

        if applied_sources and _is_ambiguous_api_evidence(req_canon, applied_blobs):
            item = SkillMatchRequirement(
                requirement=req_name,
                category=category,
                importance=importance,
                status="partial",
                credit=credit_cfg["partial"],
                evidence=list(applied_sources[:3]),
                explanation=(
                    f"Resume mentions API integration/consumption in {applied_sources[0]}, "
                    f"but does not clearly confirm building or developing '{req_name}'."
                ),
            )
        elif applied_sources:
            ev = list(applied_sources[:3])
            if in_listed:
                ev.append(f"Technical Skills ({listed_display.get(req_canon, req_name)})")
            item = SkillMatchRequirement(
                requirement=req_name,
                category=category,
                importance=importance,
                status="exact",
                credit=credit_cfg["exact"],
                evidence=ev,
                explanation=f"Directly demonstrated in {applied_sources[0]}.",
            )
        elif in_listed:
            item = SkillMatchRequirement(
                requirement=req_name,
                category=category,
                importance=importance,
                status="partial",
                credit=credit_cfg["partial"],
                evidence=[f"Listed in Technical Skills ({listed_display.get(req_canon, req_name)})"],
                explanation=(
                    f"'{req_name}' is listed under Technical Skills, but lacks direct supporting "
                    "evidence inside project or work experience descriptions."
                ),
            )
        elif category == "soft" and _contains_token(req_canon, resume_lower):
            item = SkillMatchRequirement(
                requirement=req_name,
                category=category,
                importance=importance,
                status="partial",
                credit=credit_cfg["partial"],
                evidence=["Mentioned in resume text"],
                explanation=(
                    f"'{req_name}' is mentioned in the resume text, though soft skills are best "
                    "confirmed during interviews."
                ),
            )
        else:
            related = _find_related_matches(req_canon, applied_entries, listed_canonical, listed_display)
            if related:
                sib_name, fam_desc, sib_ev = related
                item = SkillMatchRequirement(
                    requirement=req_name,
                    category=category,
                    importance=importance,
                    status="related",
                    credit=credit_cfg["related"],
                    evidence=sib_ev,
                    explanation=(
                        f"Related {fam_desc} found via '{sib_name}', which is relevant but not "
                        f"directly equivalent to '{req_name}'."
                    ),
                )
            else:
                note = (
                    f"'{req_name}' could not be verified from the uploaded resume text."
                    if category == "soft"
                    else f"No supporting evidence for '{req_name}' was found in the resume."
                )
                item = SkillMatchRequirement(
                    requirement=req_name,
                    category=category,
                    importance=importance,
                    status="not_demonstrated",
                    credit=credit_cfg["not_demonstrated"],
                    evidence=[],
                    explanation=note,
                )

        evaluated.append(item.model_dump())

    return evaluated
