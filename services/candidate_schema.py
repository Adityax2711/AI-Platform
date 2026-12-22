"""Pydantic models for validating structured candidate profiles extracted from resumes."""

from typing import Any, List, Optional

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
