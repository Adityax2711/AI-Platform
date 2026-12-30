"""Pydantic models for validating structured candidate profiles extracted from resumes."""

from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMPTY_SENTINELS = {"", "null", "none", "n/a", "na", "not specified", "unknown", "-"}


def _normalize_optional_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return str(value)
    if not isinstance(value, str):
        raise ValueError("Expected a string or null value")
    cleaned = " ".join(value.split()).strip()
    if cleaned.lower() in _EMPTY_SENTINELS:
        return None
    return cleaned


def _dedupe_str_list(value: Any) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("Expected a list of strings")

    seen = set()
    result: List[str] = []
    for item in value:
        if item is None:
            continue
        if not isinstance(item, str):
            item = str(item)
        cleaned = " ".join(item.split()).strip()
        if not cleaned or cleaned.lower() in _EMPTY_SENTINELS:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


class ContactInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None

    @field_validator("email", "phone", "location", "linkedin", "github", "portfolio", mode="before")
    @classmethod
    def clean_contact_fields(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)


class EducationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    degree: Optional[str] = None
    specialization: Optional[str] = None
    institution: Optional[str] = None
    graduation_year: Optional[str] = None
    academic_qualifications: Optional[str] = None

    @field_validator(
        "degree",
        "specialization",
        "institution",
        "graduation_year",
        "academic_qualifications",
        mode="before",
    )
    @classmethod
    def clean_edu_fields(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)


class TechnicalSkills(BaseModel):
    model_config = ConfigDict(extra="ignore")

    programming_languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    databases: List[str] = Field(default_factory=list)
    cloud: List[str] = Field(default_factory=list)
    ai_ml: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)
    other: List[str] = Field(default_factory=list)

    @field_validator(
        "programming_languages",
        "frameworks",
        "databases",
        "cloud",
        "ai_ml",
        "tools",
        "other",
        mode="before",
    )
    @classmethod
    def clean_skill_lists(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)


class WorkExperienceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    role: Optional[str] = None
    company: Optional[str] = None
    duration: Optional[str] = None
    responsibilities: List[str] = Field(default_factory=list)

    @field_validator("role", "company", "duration", mode="before")
    @classmethod
    def clean_work_fields(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator("responsibilities", mode="before")
    @classmethod
    def clean_work_responsibilities(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)


class InternshipItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    role: Optional[str] = None
    company: Optional[str] = None
    duration: Optional[str] = None
    responsibilities: List[str] = Field(default_factory=list)

    @field_validator("role", "company", "duration", mode="before")
    @classmethod
    def clean_intern_fields(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator("responsibilities", mode="before")
    @classmethod
    def clean_intern_responsibilities(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)


class ProjectItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: Optional[str] = None
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    duration: Optional[str] = None

    @field_validator("name", "description", "duration", mode="before")
    @classmethod
    def clean_project_fields(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator("technologies", mode="before")
    @classmethod
    def clean_project_tech(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)


class CertificationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: Optional[str] = None
    issuer: Optional[str] = None
    date: Optional[str] = None

    @field_validator("name", "issuer", "date", mode="before")
    @classmethod
    def clean_cert_fields(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)


class CandidateProfile(BaseModel):
    """Normalized, strictly validated candidate profile extracted from resume text."""

    model_config = ConfigDict(extra="ignore")

    candidate_name: Optional[str] = None
    contact: ContactInfo = Field(default_factory=ContactInfo)
    education: List[EducationItem] = Field(default_factory=list)
    technical_skills: TechnicalSkills = Field(default_factory=TechnicalSkills)
    experience_years: Optional[float] = Field(default=None, ge=0.0, le=60.0)
    work_experience: List[WorkExperienceItem] = Field(default_factory=list)
    internships: List[InternshipItem] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    certifications: List[CertificationItem] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    publications: List[str] = Field(default_factory=list)
    extracurriculars: List[str] = Field(default_factory=list)
    extraction_warnings: List[str] = Field(default_factory=list)

    @field_validator("candidate_name", mode="before")
    @classmethod
    def clean_name(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator("experience_years", mode="before")
    @classmethod
    def clean_experience_years(cls, value: Any) -> Optional[float]:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip().lower()
            if cleaned in _EMPTY_SENTINELS:
                return None
            return round(float(cleaned), 2)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return round(float(value), 2)
        raise ValueError("experience_years must be a number or null")

    @field_validator("contact", mode="before")
    @classmethod
    def default_contact_if_null(cls, value: Any) -> Any:
        return {} if value is None else value

    @field_validator("technical_skills", mode="before")
    @classmethod
    def default_skills_if_null(cls, value: Any) -> Any:
        return {} if value is None else value

    @field_validator(
        "education",
        "work_experience",
        "internships",
        "projects",
        "certifications",
        mode="before",
    )
    @classmethod
    def default_list_if_null(cls, value: Any) -> Any:
        return [] if value is None else value

    @field_validator("achievements", "publications", "extracurriculars", "extraction_warnings", mode="before")
    @classmethod
    def clean_additional_lists(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)


# ════════════════════════════════════════════════════════════════════════
# PHASE 2A: JOB DESCRIPTION & EXPLAINABLE MATCHING SCHEMAS
# ════════════════════════════════════════════════════════════════════════

class JobDescriptionProfile(BaseModel):
    """Structured requirements extracted from a target job description."""

    model_config = ConfigDict(extra="ignore")

    job_title: Optional[str] = None
    company_name: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    required_soft_skills: List[str] = Field(default_factory=list)
    preferred_soft_skills: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    experience_requirements: Optional[str] = None
    responsibilities: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)

    @field_validator("job_title", "company_name", "experience_requirements", mode="before")
    @classmethod
    def clean_jd_scalars(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator(
        "required_skills",
        "preferred_skills",
        "required_soft_skills",
        "preferred_soft_skills",
        "education_requirements",
        "responsibilities",
        "technologies",
        "keywords",
        mode="before",
    )
    @classmethod
    def clean_jd_lists(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)


class SkillMatchRequirement(BaseModel):
    """Single requirement evaluated by the Python skill matching engine."""

    model_config = ConfigDict(extra="ignore")

    requirement: str
    category: Literal["technical", "soft", "tool"] = "technical"
    importance: Literal["required", "preferred"] = "required"
    status: Literal["exact", "related", "partial", "not_demonstrated"] = "not_demonstrated"
    credit: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence: List[str] = Field(default_factory=list)
    explanation: str = ""


class MatchAIExplanation(BaseModel):
    """Grounded AI narrative explaining Python matching results without altering the score."""

    model_config = ConfigDict(extra="ignore")

    strengths: List[str] = Field(default_factory=list)
    main_skill_gaps: List[str] = Field(default_factory=list)
    relevant_projects: List[str] = Field(default_factory=list)
    weak_sections: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    confirmation_questions: List[str] = Field(default_factory=list)

    @field_validator(
        "strengths",
        "main_skill_gaps",
        "relevant_projects",
        "weak_sections",
        "recommendations",
        "confirmation_questions",
        mode="before",
    )
    @classmethod
    def clean_explanation_lists(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)


class MissingSkillFinding(BaseModel):
    """Transparent classification of a skill gap."""

    model_config = ConfigDict(extra="ignore")

    skill: str
    status: Literal["absent", "not_clearly_demonstrated", "not_verifiable"] = "absent"
    explanation: str

    @field_validator("skill", "explanation", mode="before")
    @classmethod
    def clean_gap_text(cls, value: Any) -> str:
        cleaned = _normalize_optional_str(value)
        return cleaned or ""


class MatchCriteriaItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    criterion: str
    score: int = Field(default=0, ge=0, le=100)
    weight_pct: int = Field(default=0, ge=0, le=100)
    note: str = ""


class MatchAnalysis(BaseModel):
    """Explainable resume-to-job match indicator (NOT a guaranteed ATS score)."""

    model_config = ConfigDict(extra="ignore")

    explainable_match_score: int = Field(default=0, ge=0, le=100)
    match_band: str = "Moderate Alignment"
    disclaimer: str = (
        "This explainable indicator reflects transparent resume-to-job alignment criteria "
        "based strictly on text present in the uploaded resume. It is not a guaranteed ATS score "
        "or a guarantee of hiring selection."
    )
    criteria_breakdown: List[MatchCriteriaItem] = Field(default_factory=list)
    relevant_skills_found: List[str] = Field(default_factory=list)
    missing_skills: List[MissingSkillFinding] = Field(default_factory=list)
    relevant_projects: List[str] = Field(default_factory=list)
    experience_relevance: str = ""
    missing_sections: List[str] = Field(default_factory=list)
    weak_descriptions: List[str] = Field(default_factory=list)
    keyword_recommendations: List[str] = Field(default_factory=list)


# ════════════════════════════════════════════════════════════════════════
# PHASE 2B: AI RESUME IMPROVEMENT ENGINE SCHEMAS
# ════════════════════════════════════════════════════════════════════════

class ImprovementSuggestion(BaseModel):
    """Single grounded, reviewable resume improvement suggestion."""

    model_config = ConfigDict(extra="ignore")

    id: str = ""
    section: Literal[
        "summary",
        "skills",
        "work_experience",
        "internships",
        "projects",
        "education",
        "certifications",
        "achievements",
    ] = "summary"
    item_index: Optional[int] = None
    field: Optional[str] = None
    original_content: str = ""
    improved_content: str = ""
    reason: str = ""
    supporting_evidence: str = ""
    requires_confirmation: bool = True

    @field_validator(
        "id",
        "original_content",
        "improved_content",
        "reason",
        "supporting_evidence",
        mode="before",
    )
    @classmethod
    def clean_suggestion_strings(cls, value: Any) -> str:
        if value is None:
            return ""
        return " ".join(str(value).split()).strip()


class ResumeOptimizationResult(BaseModel):
    """Structured AI improvement suggestions grounded strictly in candidate evidence."""

    model_config = ConfigDict(extra="ignore")

    improved_summary: Optional[str] = None
    organized_skills: TechnicalSkills = Field(default_factory=TechnicalSkills)
    skills_to_learn: List[str] = Field(default_factory=list)
    suggestions: List[ImprovementSuggestion] = Field(default_factory=list)
    general_recommendations: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    @field_validator("improved_summary", mode="before")
    @classmethod
    def clean_summary(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator("organized_skills", mode="before")
    @classmethod
    def default_org_skills(cls, value: Any) -> Any:
        return {} if value is None else value

    @field_validator("skills_to_learn", "general_recommendations", "warnings", mode="before")
    @classmethod
    def clean_opt_lists(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)

    @field_validator("suggestions", mode="before")
    @classmethod
    def default_suggestions(cls, value: Any) -> Any:
        return [] if value is None else value


# ════════════════════════════════════════════════════════════════════════
# PHASE 2C / 2D: CANDIDATE-APPROVED RESUME FOR PDF GENERATION
# ════════════════════════════════════════════════════════════════════════

class ApprovedResumePayload(BaseModel):
    """Strictly validated candidate-approved resume ready for ReportLab PDF generation."""

    model_config = ConfigDict(extra="ignore")

    template: Literal["modern", "minimal_ats", "technical"] = "modern"
    candidate_name: Optional[str] = None
    target_role: Optional[str] = None
    professional_summary: Optional[str] = None
    contact: ContactInfo = Field(default_factory=ContactInfo)
    education: List[EducationItem] = Field(default_factory=list)
    technical_skills: TechnicalSkills = Field(default_factory=TechnicalSkills)
    work_experience: List[WorkExperienceItem] = Field(default_factory=list)
    internships: List[InternshipItem] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    certifications: List[CertificationItem] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    publications: List[str] = Field(default_factory=list)
    extracurriculars: List[str] = Field(default_factory=list)

    @field_validator("candidate_name", "target_role", "professional_summary", mode="before")
    @classmethod
    def clean_header_scalars(cls, value: Any) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator("contact", "technical_skills", mode="before")
    @classmethod
    def default_nested_dicts(cls, value: Any) -> Any:
        return {} if value is None else value

    @field_validator(
        "education",
        "work_experience",
        "internships",
        "projects",
        "certifications",
        mode="before",
    )
    @classmethod
    def default_nested_lists(cls, value: Any) -> Any:
        return [] if value is None else value

    @field_validator("achievements", "publications", "extracurriculars", mode="before")
    @classmethod
    def clean_approved_lists(cls, value: Any) -> List[str]:
        return _dedupe_str_list(value)
