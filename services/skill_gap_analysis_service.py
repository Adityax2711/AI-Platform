"""Deterministic Candidate-to-Role Skill Gap Analysis Engine — Phase 3.

Compares:
  - Phase 1 Role Competency Benchmarks (services/skill_benchmark_service.py)
  - Phase 2 Evidence-Backed Candidate Skill Profiles (services/skill_extraction_service.py)

Core Principles:
  - 100% deterministic Python math for match scores, weights, coverage, and severity.
  - Gemini/Groq ONLY generates an optional narrative explanation AFTER calculation
    and NEVER modifies scores, gaps, or verification statuses.
  - Never invents numerical candidate proficiency from resume keywords.
  - When no skills carry verified/assessed proficiency, returns:
        overall_verified_match_pct = None
        analysis_status = "insufficient_verified_data"
    while still reporting a clearly labeled `evidence_coverage_pct`.
  - Unverified skills are NEVER classified as Critical gaps.
  - Strict owner_id isolation for all stored analysis reports.
"""

import contextlib
import datetime
import json
import re
import sqlite3
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from services.ai_provider import AIProviderError, generate_structured_json
from services.skill_benchmark_service import (
    BenchmarkError,
    PROFICIENCY_SCALE,
    _resolve_db_path,
    get_role_seniority_benchmark,
)
from services.skill_extraction_service import (
    SkillExtractionError,
    get_candidate_skill_profile,
    map_skill_to_benchmark,
)

ANALYSIS_SCHEMA_VERSION = "3.0.0"

EvidenceState = Literal[
    "Mentioned",
    "Evidence Found",
    "Repeated Application",
    "Assessed",
    "Manually Verified",
    "Unverified",
]

SeverityLabel = Literal[
    "Meets",
    "Low",
    "Moderate",
    "Critical",
    "Missing / Unverified",
    "Mentioned / Needs Assessment",
    "Evidence Found / Needs Assessment",
    "Repeated Application / Needs Assessment",
]

EXPLANATION_SYSTEM_PROMPT = (
    "You are an objective HR Analytics Explanation Assistant for HireAI.\n"
    "You receive a PRE-COMPUTED, DETERMINISTIC skill gap report in JSON.\n"
    "STRICT RULES:\n"
    "1. NEVER recalculate, alter, or contradict the deterministic scores, weights, or severity labels.\n"
    "2. NEVER invent candidate skills, experience, certifications, or verified proficiency scores.\n"
    "3. NEVER describe 'Mentioned' or 'Evidence Found' resume skills as verified proficiency.\n"
    "4. Clearly explain which skills lack verified proficiency and recommend what to assess next.\n"
    "5. Do NOT generate a 90-day learning roadmap, course recommendations, or training assignments (Phase 4).\n"
    "6. Return strict JSON matching the requested schema."
)


# ════════════════════════════════════════════════════════════════════════
# CONFIGURABLE THRESHOLDS & SCHEMAS
# ════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class GapSeverityThresholds:
    """Documented, configurable thresholds for verified proficiency gap ratios."""

    low_max: float = 0.20       # 0 < gap_ratio <= 0.20 -> Low
    moderate_max: float = 0.50  # 0.20 < gap_ratio <= 0.50 -> Moderate
    # gap_ratio > 0.50 -> Critical


DEFAULT_THRESHOLDS = GapSeverityThresholds()


class GapAnalysisError(Exception):
    """Safe domain error carrying HTTP status code and error code."""

    def __init__(self, message: str, status_code: int = 400, error_code: str = "gap_analysis_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


class VerifiedProficiencyInput(BaseModel):
    """Validated optional verified/assessed proficiency input for a single skill."""

    model_config = ConfigDict(extra="ignore")

    skill_name: str = Field(..., min_length=1, max_length=100)
    proficiency: int = Field(..., ge=1, le=5)
    evidence_state: Literal["Assessed", "Manually Verified"] = "Assessed"
    assessment_source: str = Field(default="Verified Assessment", min_length=2, max_length=120)


class GapExplanationPayload(BaseModel):
    """Validated optional narrative explanation from Gemini/Groq (read-only over scores)."""

    model_config = ConfigDict(extra="ignore")

    strengths_summary: str = ""
    verified_gaps_summary: str = ""
    unverified_areas_to_assess: List[str] = Field(default_factory=list)
    priority_focus: List[str] = Field(default_factory=list)
    role_relevance_notes: str = ""

    @field_validator("unverified_areas_to_assess", "priority_focus", mode="before")
    @classmethod
    def clean_list(cls, v: Any) -> List[str]:
        if not isinstance(v, list):
            return []
        return [" ".join(str(x).split()).strip() for x in v if x and str(x).strip()][:10]


# ════════════════════════════════════════════════════════════════════════
# SQLITE PERSISTENCE (REUSES hireai_benchmarks.db + STRICT owner_id)
# ════════════════════════════════════════════════════════════════════════

@contextlib.contextmanager
def _get_conn():
    conn = sqlite3.connect(_resolve_db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_tables(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS skill_gap_analyses (
            analysis_id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL,
            candidate_id TEXT NOT NULL,
            extraction_id TEXT,
            role_id TEXT NOT NULL,
            seniority_level TEXT NOT NULL,
            benchmark_version TEXT NOT NULL,
            analysis_status TEXT NOT NULL,
            overall_verified_match_pct REAL,
            evidence_coverage_pct REAL NOT NULL,
            created_at TEXT NOT NULL,
            report_json TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_sga_owner_cand ON skill_gap_analyses (owner_id, candidate_id, created_at DESC)"
    )


def _save_analysis(owner_id: str, report: Dict[str, Any]) -> None:
    with _get_conn() as conn:
        _ensure_tables(conn)
        conn.execute(
            """
            INSERT INTO skill_gap_analyses (
                analysis_id, owner_id, candidate_id, extraction_id,
                role_id, seniority_level, benchmark_version,
                analysis_status, overall_verified_match_pct,
                evidence_coverage_pct, created_at, report_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report["analysis_id"],
                owner_id,
                report["candidate_id"],
                report.get("extraction_id"),
                report["role_id"],
                report["seniority_level"],
                report["benchmark_version"],
                report["analysis_status"],
                report["overall_verified_match_pct"],
                report["evidence_coverage_pct"],
                report["analyzed_at"],
                json.dumps(report, ensure_ascii=False),
            ),
        )


def get_analysis_by_id(analysis_id: str, owner_id: str) -> Dict[str, Any]:
    """Retrieve a persisted skill gap analysis report with strict owner isolation."""
    clean_id = (analysis_id or "").strip()
    if not clean_id:
        raise GapAnalysisError("Invalid analysis_id.", status_code=400, error_code="invalid_analysis_id")

    with _get_conn() as conn:
        _ensure_tables(conn)
        row = conn.execute(
            "SELECT owner_id, report_json FROM skill_gap_analyses WHERE analysis_id = ?",
            (clean_id,),
        ).fetchone()

    if not row:
        raise GapAnalysisError("Skill gap analysis report not found.", status_code=404, error_code="not_found")
    if row["owner_id"] != owner_id:
        raise GapAnalysisError("Unauthorized access to skill gap analysis report.", status_code=403, error_code="forbidden")
    return json.loads(row["report_json"])


def list_candidate_analyses(candidate_id: str, owner_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    """List previous gap analysis summaries for a candidate strictly owned by owner_id."""
    clean_cid = (candidate_id or "").strip()
    if not clean_cid or not re.match(r"^[A-Za-z0-9._\-]{2,80}$", clean_cid):
        raise GapAnalysisError("Invalid candidate_id.", status_code=400, error_code="invalid_candidate_id")

    with _get_conn() as conn:
        _ensure_tables(conn)
        any_row = conn.execute(
            "SELECT owner_id FROM skill_gap_analyses WHERE candidate_id = ? LIMIT 1",
            (clean_cid,),
        ).fetchone()
        if any_row and any_row["owner_id"] != owner_id:
            # Verify no row exists for this caller before raising 403
            own_cnt = conn.execute(
                "SELECT COUNT(*) FROM skill_gap_analyses WHERE candidate_id = ? AND owner_id = ?",
                (clean_cid, owner_id),
            ).fetchone()[0]
            if own_cnt == 0:
                raise GapAnalysisError("Unauthorized access to candidate analyses.", status_code=403, error_code="forbidden")

        rows = conn.execute(
            """
            SELECT analysis_id, candidate_id, extraction_id, role_id, seniority_level,
                   benchmark_version, analysis_status, overall_verified_match_pct,
                   evidence_coverage_pct, created_at
            FROM skill_gap_analyses
            WHERE owner_id = ? AND candidate_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (owner_id, clean_cid, max(1, min(50, limit))),
        ).fetchall()

    return [
        {
            "analysis_id": r["analysis_id"],
            "candidate_id": r["candidate_id"],
            "extraction_id": r["extraction_id"],
            "role_id": r["role_id"],
            "seniority_level": r["seniority_level"],
            "benchmark_version": r["benchmark_version"],
            "analysis_status": r["analysis_status"],
            "overall_verified_match_pct": r["overall_verified_match_pct"],
            "evidence_coverage_pct": r["evidence_coverage_pct"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


# ════════════════════════════════════════════════════════════════════════
# CANONICAL MATCHING, SEVERITY & DETERMINISTIC SCORING
# ════════════════════════════════════════════════════════════════════════

def _normalize_key(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9+#./]+", " ", (name or "").lower()).split()).strip()


def match_candidate_skills_to_benchmark(
    benchmark_skills: List[Dict[str, Any]],
    candidate_skills: List[Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    """Match Phase 2 candidate skills to Phase 1 canonical benchmark skills.

    Returns:
      - matched_by_canon_key: {canon_lower: {candidate_skill, match_type, mapping_confidence}}
      - additional_candidate_skills: valid candidate skills NOT in the target role benchmark
    """
    bench_keys = {s["skill_name"].lower(): s["skill_name"] for s in benchmark_skills}
    matched: Dict[str, Dict[str, Any]] = {}
    additional: List[Dict[str, Any]] = []

    for c_skill in candidate_skills or []:
        orig_name = c_skill.get("original_resume_term") or c_skill.get("skill_name") or ""
        norm_name = c_skill.get("normalized_skill_name") or c_skill.get("skill_name") or orig_name
        norm_low = norm_name.lower()
        orig_low = orig_name.lower()

        match_entry = None
        if norm_low in bench_keys:
            canon = bench_keys[norm_low]
            match_type = "exact" if orig_low == canon.lower() else (
                "alias" if c_skill.get("mapping_confidence", 0) == 0.9 else "normalized"
            )
            conf = 1.0 if match_type == "exact" else float(c_skill.get("mapping_confidence") or 0.9)
            match_entry = (canon, match_type, conf)
        else:
            # Re-run conservative Phase 2 alias mapping in case raw skill wasn't pre-normalized
            remapped = map_skill_to_benchmark(orig_name or norm_name, c_skill.get("skill_category") or "Other")
            rc_low = remapped["normalized_skill_name"].lower()
            if remapped["benchmark_mapped"] and rc_low in bench_keys:
                match_entry = (bench_keys[rc_low], "alias", float(remapped["mapping_confidence"]))

        if match_entry:
            canon, m_type, m_conf = match_entry
            ck = canon.lower()
            # Keep strongest candidate record if duplicates existed
            if ck not in matched or m_conf > matched[ck]["mapping_confidence"]:
                matched[ck] = {
                    "candidate_skill": c_skill,
                    "candidate_original_skill": orig_name,
                    "canonical_benchmark_skill": canon,
                    "match_type": m_type,
                    "mapping_confidence": round(m_conf, 2),
                }
        else:
            additional.append({
                "skill_name": norm_name,
                "original_resume_term": orig_name,
                "skill_category": c_skill.get("skill_category") or "Other",
                "verification_status": c_skill.get("verification_status") or "Mentioned",
                "evidence_strength": c_skill.get("evidence_strength") or "Explicit Mention",
            })

    return matched, additional


def _resolve_evidence_state(c_skill: Optional[Dict[str, Any]], verified_entry: Optional[Dict[str, Any]]) -> EvidenceState:
    if verified_entry:
        return verified_entry["evidence_state"]
    if not c_skill:
        return "Unverified"
    strength = c_skill.get("evidence_strength") or ""
    v_status = c_skill.get("verification_status") or ""
    if strength == "Repeated Application" and v_status == "Evidence Found":
        return "Repeated Application"
    if v_status == "Evidence Found":
        return "Evidence Found"
    if v_status == "Mentioned":
        return "Mentioned"
    return "Unverified"


def classify_gap_severity(
    required_proficiency: int,
    candidate_proficiency: Optional[int],
    evidence_state: EvidenceState,
    thresholds: GapSeverityThresholds = DEFAULT_THRESHOLDS,
) -> Tuple[Optional[int], Optional[float], SeverityLabel]:
    """Deterministically compute (gap, gap_ratio, severity).

    NEVER marks an unverified skill as Critical.
    """
    if candidate_proficiency is not None and evidence_state in ("Assessed", "Manually Verified"):
        gap = max(0, int(required_proficiency) - int(candidate_proficiency))
        gap_ratio = round(gap / max(int(required_proficiency), 1), 4)
        if gap == 0:
            return 0, 0.0, "Meets"
        if gap_ratio <= thresholds.low_max:
            return gap, gap_ratio, "Low"
        if gap_ratio <= thresholds.moderate_max:
            return gap, gap_ratio, "Moderate"
        return gap, gap_ratio, "Critical"

    # Unverified / resume-only states
    if evidence_state == "Repeated Application":
        return None, None, "Repeated Application / Needs Assessment"
    if evidence_state == "Evidence Found":
        return None, None, "Evidence Found / Needs Assessment"
    if evidence_state == "Mentioned":
        return None, None, "Mentioned / Needs Assessment"
    return None, None, "Missing / Unverified"


def calculate_deterministic_gap_report(
    benchmark: Dict[str, Any],
    candidate_profile: Dict[str, Any],
    verified_proficiencies: Optional[List[Dict[str, Any]]] = None,
    thresholds: GapSeverityThresholds = DEFAULT_THRESHOLDS,
) -> Dict[str, Any]:
    """Pure deterministic Python calculation comparing Phase 1 benchmark vs Phase 2 profile.

    No LLM calls happen here.
    """
    bench_skills: List[Dict[str, Any]] = benchmark.get("skills") or []
    cand_skills: List[Dict[str, Any]] = candidate_profile.get("extracted_skills") or []

    # Validate optional assessed/manually-verified proficiency records
    verified_by_key: Dict[str, Dict[str, Any]] = {}
    for vp in verified_proficiencies or []:
        parsed = VerifiedProficiencyInput.model_validate(vp)
        remapped = map_skill_to_benchmark(parsed.skill_name, "Other")
        key = remapped["normalized_skill_name"].lower() if remapped["benchmark_mapped"] else parsed.skill_name.lower()
        verified_by_key[key] = parsed.model_dump()

    matched_map, additional_skills = match_candidate_skills_to_benchmark(bench_skills, cand_skills)

    comparison: List[Dict[str, Any]] = []
    meets_list: List[str] = []
    low_list: List[str] = []
    moderate_list: List[str] = []
    critical_list: List[str] = []
    missing_list: List[str] = []
    unverified_list: List[str] = []

    eligible_weight_sum = 0.0
    weighted_match_sum = 0.0
    evidence_covered_weight = 0.0
    total_bench_weight = 0.0
    must_have_count = 0
    preferred_count = 0

    for b in bench_skills:
        skill_name = b["skill_name"]
        sk_key = skill_name.lower()
        req_prof = int(b["required_proficiency"])
        skill_w = float(b["weight"])
        skill_type = b["skill_type"]

        total_bench_weight += skill_w
        if skill_type == "Must Have":
            must_have_count += 1
        else:
            preferred_count += 1

        m_info = matched_map.get(sk_key)
        c_skill = m_info["candidate_skill"] if m_info else None
        v_entry = verified_by_key.get(sk_key)

        evidence_state = _resolve_evidence_state(c_skill, v_entry)
        cand_prof: Optional[int] = int(v_entry["proficiency"]) if v_entry else None
        assessment_source = v_entry["assessment_source"] if v_entry else (
            "Resume Evidence Only (Not Assessed)" if c_skill else "No Evidence Found"
        )

        # Evidence coverage tracks resume evidence OR verified evidence separately from proficiency!
        has_any_evidence = bool(c_skill) or bool(v_entry)
        if has_any_evidence:
            evidence_covered_weight += skill_w

        gap, gap_ratio, severity = classify_gap_severity(req_prof, cand_prof, evidence_state, thresholds)

        skill_match_val: Optional[float] = None
        if cand_prof is not None and evidence_state in ("Assessed", "Manually Verified"):
            skill_match_val = min(cand_prof / max(req_prof, 1), 1.0)
            eligible_weight_sum += skill_w
            weighted_match_sum += skill_w * skill_match_val

        # Bucket summary lists
        if severity == "Meets":
            meets_list.append(skill_name)
        elif severity == "Low":
            low_list.append(skill_name)
        elif severity == "Moderate":
            moderate_list.append(skill_name)
        elif severity == "Critical":
            critical_list.append(skill_name)
        elif severity == "Missing / Unverified":
            missing_list.append(skill_name)
            unverified_list.append(skill_name)
        else:
            unverified_list.append(skill_name)

        comparison.append({
            "skill_name": skill_name,
            "skill_category": b["skill_category"],
            "skill_type": skill_type,
            "importance": b["importance"],
            "weight": round(skill_w, 6),
            "weight_pct": round(skill_w * 100, 1),
            "required_proficiency": req_prof,
            "required_proficiency_label": PROFICIENCY_SCALE.get(req_prof, str(req_prof)),
            "candidate_proficiency": cand_prof,
            "candidate_proficiency_label": PROFICIENCY_SCALE.get(cand_prof, "Not verified") if cand_prof is not None else "Not verified",
            "evidence_state": evidence_state,
            "assessment_source": assessment_source,
            "match_type": m_info["match_type"] if m_info else ("verified_only" if v_entry else "unmatched"),
            "candidate_original_skill": m_info["candidate_original_skill"] if m_info else None,
            "mapping_confidence": m_info["mapping_confidence"] if m_info else (1.0 if v_entry else 0.0),
            "gap": gap,
            "gap_ratio": gap_ratio,
            "skill_match_ratio": round(skill_match_val, 4) if skill_match_val is not None else None,
            "severity": severity,
            "evidence_text": c_skill.get("evidence_text") if c_skill else None,
            "evidence_type": c_skill.get("evidence_type") if c_skill else None,
            "source_location": c_skill.get("source_location") if c_skill else None,
        })

    total_bench_weight = round(total_bench_weight, 4)
    eligible_weight_sum = round(eligible_weight_sum, 4)
    evidence_coverage_pct = (
        round((evidence_covered_weight / total_bench_weight) * 100, 1)
        if total_bench_weight > 0 else 0.0
    )

    if eligible_weight_sum > 0:
        overall_verified_match_pct: Optional[float] = round((weighted_match_sum / eligible_weight_sum) * 100, 1)
        analysis_status = "completed"
    else:
        overall_verified_match_pct = None
        analysis_status = "insufficient_verified_data"

    return {
        "analysis_id": uuid.uuid4().hex,
        "schema_version": ANALYSIS_SCHEMA_VERSION,
        "analyzed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "candidate_id": candidate_profile["candidate_id"],
        "resume_id": candidate_profile.get("resume_id"),
        "extraction_id": candidate_profile.get("extraction_id"),
        "role_id": benchmark["role_id"],
        "role_name": benchmark["role_name"],
        "seniority_level": benchmark["seniority_level"],
        "benchmark_version": benchmark["benchmark_version"],
        "analysis_status": analysis_status,
        "overall_verified_match_pct": overall_verified_match_pct,
        "evaluated_benchmark_weight": eligible_weight_sum,
        "total_benchmark_weight": total_bench_weight,
        "evaluated_weight_pct": round((eligible_weight_sum / total_bench_weight) * 100, 1) if total_bench_weight > 0 else 0.0,
        "evidence_coverage_pct": evidence_coverage_pct,
        "required_skills_count": must_have_count,
        "preferred_skills_count": preferred_count,
        "meets_expectations": meets_list,
        "low_gaps": low_list,
        "moderate_gaps": moderate_list,
        "critical_gaps": critical_list,
        "missing_skills": missing_list,
        "unverified_skills": unverified_list,
        "additional_candidate_skills": additional_skills,
        "severity_thresholds": {
            "meets": "gap == 0",
            "low": f"0 < gap_ratio <= {thresholds.low_max}",
            "moderate": f"{thresholds.low_max} < gap_ratio <= {thresholds.moderate_max}",
            "critical": f"gap_ratio > {thresholds.moderate_max}",
        },
        "calculation_explanation": (
            "Weighted match is computed strictly in Python using only skills with Assessed or Manually Verified "
            "proficiency: skill_match = min(candidate / required, 1.0), "
            "weighted_match = sum(weight * skill_match) / sum(eligible_weights) * 100. "
            "Resume evidence coverage is tracked separately and NEVER treated as verified proficiency."
        ),
        "skill_comparison": comparison,
    }


def _generate_optional_explanation(report: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    """Generate an optional Gemini/Groq explanation without altering deterministic numbers."""
    digest = {
        "role_name": report["role_name"],
        "seniority_level": report["seniority_level"],
        "analysis_status": report["analysis_status"],
        "overall_verified_match_pct": report["overall_verified_match_pct"],
        "evidence_coverage_pct": report["evidence_coverage_pct"],
        "evaluated_weight_pct": report["evaluated_weight_pct"],
        "meets_expectations": report["meets_expectations"],
        "low_gaps": report["low_gaps"],
        "moderate_gaps": report["moderate_gaps"],
        "critical_gaps": report["critical_gaps"],
        "missing_skills": report["missing_skills"],
        "unverified_skills": report["unverified_skills"][:15],
        "additional_candidate_skills": [s["skill_name"] for s in report["additional_candidate_skills"][:10]],
    }
    try:
        expl, _provider = generate_structured_json(
            system_prompt=EXPLANATION_SYSTEM_PROMPT,
            user_prompt=(
                "Explain this pre-computed deterministic skill gap report clearly and objectively.\n"
                "<DETERMINISTIC_REPORT>\n"
                f"{json.dumps(digest, ensure_ascii=False)}\n"
                "</DETERMINISTIC_REPORT>"
            ),
            response_model=GapExplanationPayload,
            temperature=0.15,
        )
        return expl, "available"
    except AIProviderError:
        return None, "unavailable"
    except Exception:
        return None, "unavailable"


def run_skill_gap_analysis(
    candidate_id: str,
    role_id: str,
    seniority: str,
    owner_id: str,
    include_ai_explanation: bool = True,
    verified_proficiencies: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Full Phase 3 orchestration: retrieve Phase 1 + Phase 2, compute deterministically, explain, persist."""
    try:
        candidate_profile = get_candidate_skill_profile(candidate_id=candidate_id, owner_id=owner_id)
    except SkillExtractionError as exc:
        raise GapAnalysisError(exc.message, status_code=exc.status_code, error_code=exc.error_code)

    try:
        benchmark = get_role_seniority_benchmark(raw_role_id=role_id, raw_seniority=seniority)
    except BenchmarkError as exc:
        raise GapAnalysisError(exc.message, status_code=exc.status_code, error_code=exc.error_code)

    if not benchmark.get("benchmarks_available") or not benchmark.get("skills"):
        raise GapAnalysisError(
            "Selected role does not have an active benchmark in Phase 1 yet.",
            status_code=400,
            error_code="benchmark_unavailable",
        )

    try:
        report = calculate_deterministic_gap_report(
            benchmark=benchmark,
            candidate_profile=candidate_profile,
            verified_proficiencies=verified_proficiencies,
        )
    except Exception as exc:
        raise GapAnalysisError(f"Invalid proficiency assessment input: {exc}", status_code=400, error_code="invalid_input")

    if include_ai_explanation:
        expl, expl_status = _generate_optional_explanation(report)
    else:
        expl, expl_status = None, "skipped"

    # Never allow AI layer to alter deterministic fields — attach read-only explanation separately
    report["ai_explanation"] = expl
    report["ai_explanation_status"] = expl_status

    _save_analysis(owner_id=owner_id, report=report)
    return report
