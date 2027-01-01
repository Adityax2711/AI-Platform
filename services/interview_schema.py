"""Pydantic v2 schemas for HireAI MNC-Level Interview Intelligence Engine."""

from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SUPPORTED_ROLES = [
    "AI Engineer",
    "Machine Learning Engineer",
    "Python Developer",
    "Backend Developer",
    "Software Engineer",
    "Full Stack Developer",
    "Java Developer",
    "Data Analyst",
    "Data Scientist",
    "DevOps Engineer",
    "Blockchain Developer",
    "Custom",
]

COMPANY_STYLES = (
    "General Top MNC interview",
    "Google-style interview",
    "Microsoft-style interview",
    "Samsung-style interview",
    "Amazon-style interview",
    "Meta-style interview",
    "Startup interview",
    "Custom company",
)

SENIORITY_LEVELS = (
    "Fresher / Graduate",
    "Junior",
    "Mid-Level",
    "Senior",
    "Custom experience level",
)

DIFFICULTY_LEVELS = ("Easy", "Medium", "Hard", "Adaptive")

INTERVIEW_TYPES = (
    "Technical Fundamentals",
    "DSA and Coding",
    "System Design",
    "Machine Learning / AI Technical",
    "Database and SQL",
    "Backend and API Development",
    "Project Deep Dive",
    "Behavioural",
    "HR",
    "Scenario-Based Problem Solving",
    "Mixed MNC Interview",
)

DURATION_QUESTION_TARGETS = {
    15: 4,
    30: 6,
    45: 8,
    60: 10,
}

# Normalize legacy/alias values for full backward compatibility
_SENIORITY_ALIASES = {
    "fresher": "Fresher / Graduate",
    "fresher / graduate": "Fresher / Graduate",
    "graduate": "Fresher / Graduate",
    "internship": "Fresher / Graduate",
    "junior": "Junior",
    "mid-level": "Mid-Level",
    "mid": "Mid-Level",
    "senior": "Senior",
    "custom": "Custom experience level",
    "custom experience level": "Custom experience level",
}

_DIFFICULTY_ALIASES = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
    "adaptive": "Adaptive",
    "mixed": "Adaptive",
}

_ROUND_ALIASES = {
    "technical": "Technical Fundamentals",
    "technical fundamentals": "Technical Fundamentals",
    "dsa and coding": "DSA and Coding",
    "dsa": "DSA and Coding",
    "coding": "DSA and Coding",
    "system design": "System Design",
    "machine learning / ai technical": "Machine Learning / AI Technical",
    "ml / ai": "Machine Learning / AI Technical",
    "database and sql": "Database and SQL",
    "sql": "Database and SQL",
    "backend and api development": "Backend and API Development",
    "backend": "Backend and API Development",
    "project-based": "Project Deep Dive",
    "project deep dive": "Project Deep Dive",
    "behavioral": "Behavioural",
    "behavioural": "Behavioural",
    "hr": "HR",
    "scenario-based problem solving": "Scenario-Based Problem Solving",
    "mixed": "Mixed MNC Interview",
    "mixed mnc interview": "Mixed MNC Interview",
}

_COMPANY_ALIASES = {
    "general": "General Top MNC interview",
    "general top mnc interview": "General Top MNC interview",
    "google": "Google-style interview",
    "google-style interview": "Google-style interview",
    "microsoft": "Microsoft-style interview",
    "microsoft-style interview": "Microsoft-style interview",
    "samsung": "Samsung-style interview",
    "samsung-style interview": "Samsung-style interview",
    "amazon": "Amazon-style interview",
    "amazon-style interview": "Amazon-style interview",
    "meta": "Meta-style interview",
    "meta-style interview": "Meta-style interview",
    "startup": "Startup interview",
    "startup interview": "Startup interview",
    "custom": "Custom company",
    "custom company": "Custom company",
}


def _clean_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = " ".join(str(val).split()).strip()
    return s if s else None


def _clean_str_list(val: Any) -> List[str]:
    if not isinstance(val, list):
        return []
    out: List[str] = []
    seen = set()
    for item in val:
        s = _clean_str(item)
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


class InterviewConfig(BaseModel):
    """Validated configuration for MNC-level Interview Preparation & Live Mock Interviews."""

    model_config = ConfigDict(extra="ignore")

    role: str = "Software Engineer"
    custom_role: Optional[str] = None
    company_style: str = "General Top MNC interview"
    custom_company: Optional[str] = None
    seniority: str = "Junior"
    custom_experience: Optional[str] = None
    difficulty: Literal["Easy", "Medium", "Hard", "Adaptive"] = "Medium"
    interview_type: str = "Mixed MNC Interview"
    duration_minutes: Literal[15, 30, 45, 60] = 30
    coaching_mode: bool = False
    job_description: Optional[str] = None
    project_details: Optional[str] = None
    resume_id: Optional[str] = None
    topic_filter: Optional[str] = None
    exclude_questions: List[str] = Field(default_factory=list)

    @field_validator(
        "role",
        "custom_role",
        "custom_company",
        "custom_experience",
        "job_description",
        "project_details",
        "resume_id",
        "topic_filter",
        mode="before",
    )
    @classmethod
    def sanitize_strings(cls, v: Any) -> Optional[str]:
        return _clean_str(v)

    @field_validator("company_style", mode="before")
    @classmethod
    def normalize_company(cls, v: Any) -> str:
        s = (_clean_str(v) or "General Top MNC interview").lower()
        return _COMPANY_ALIASES.get(s, "General Top MNC interview")

    @field_validator("seniority", mode="before")
    @classmethod
    def normalize_seniority(cls, v: Any) -> str:
        s = (_clean_str(v) or "Junior").lower()
        return _SENIORITY_ALIASES.get(s, "Junior")

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, v: Any) -> str:
        s = (_clean_str(v) or "Medium").lower()
        if s not in _DIFFICULTY_ALIASES:
            raise ValueError(f"Unsupported difficulty: {v}")
        return _DIFFICULTY_ALIASES[s]

    @field_validator("interview_type", mode="before")
    @classmethod
    def normalize_round(cls, v: Any) -> str:
        s = (_clean_str(v) or "Mixed MNC Interview").lower()
        return _ROUND_ALIASES.get(s, "Mixed MNC Interview")

    @field_validator("exclude_questions", mode="before")
    @classmethod
    def clean_excludes(cls, v: Any) -> List[str]:
        return _clean_str_list(v)[:30]

    def resolved_role(self) -> str:
        if self.role == "Custom" and self.custom_role:
            return self.custom_role[:100]
        if self.role in SUPPORTED_ROLES and self.role != "Custom":
            return self.role
        return (self.custom_role or self.role or "Software Engineer")[:100]

    def resolved_company(self) -> str:
        if self.company_style == "Custom company" and self.custom_company:
            return f"{self.custom_company[:60]}-style interview"
        return self.company_style

    def resolved_seniority(self) -> str:
        if self.seniority == "Custom experience level" and self.custom_experience:
            return self.custom_experience[:60]
        return self.seniority

    def target_question_count(self) -> int:
        return DURATION_QUESTION_TARGETS.get(self.duration_minutes, 6)


class CodingDetails(BaseModel):
    model_config = ConfigDict(extra="ignore")

    problem_statement: Optional[str] = None
    examples: List[str] = Field(default_factory=list)
    constraints: Optional[str] = None
    approach: Optional[str] = None
    edge_cases: List[str] = Field(default_factory=list)
    sample_code: Optional[str] = None
    time_complexity: Optional[str] = None
    space_complexity: Optional[str] = None
    explanation: Optional[str] = None

    @field_validator("examples", "edge_cases", mode="before")
    @classmethod
    def clean_code_lists(cls, v: Any) -> List[str]:
        return _clean_str_list(v)


class SystemDesignDetails(BaseModel):
    model_config = ConfigDict(extra="ignore")

    problem_statement: Optional[str] = None
    functional_requirements: List[str] = Field(default_factory=list)
    non_functional_requirements: List[str] = Field(default_factory=list)
    architecture_components: List[str] = Field(default_factory=list)
    data_model: Optional[str] = None
    api_design: List[str] = Field(default_factory=list)
    scalability: Optional[str] = None
    reliability: Optional[str] = None
    security: Optional[str] = None
    trade_offs: List[str] = Field(default_factory=list)

    @field_validator(
        "functional_requirements",
        "non_functional_requirements",
        "architecture_components",
        "api_design",
        "trade_offs",
        mode="before",
    )
    @classmethod
    def clean_sd_lists(cls, v: Any) -> List[str]:
        return _clean_str_list(v)


class PrepQuestionItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question_id: Optional[str] = None
    role: Optional[str] = None
    company_style: Optional[str] = None
    interview_round: Optional[str] = None
    category: str = "Technical Fundamentals"
    difficulty: str = "Medium"
    topic: str = "Core Fundamentals"
    question: str
    question_intent: str = ""
    why_asked: str = ""
    key_concepts: List[str] = Field(default_factory=list)
    expected_concepts: List[str] = Field(default_factory=list)
    evaluation_criteria: List[str] = Field(default_factory=list)
    suggested_time_limit_sec: int = Field(default=300, ge=60, le=1800)
    follow_up_strategy: str = ""
    detailed_explanation: str = ""
    sample_answer: str = ""
    practical_example: str = ""
    common_mistakes: List[str] = Field(default_factory=list)
    follow_up_questions: List[str] = Field(default_factory=list)
    behavioral_framework: Optional[str] = None
    coding_details: Optional[CodingDetails] = None
    system_design_details: Optional[SystemDesignDetails] = None

    @field_validator(
        "key_concepts",
        "expected_concepts",
        "evaluation_criteria",
        "common_mistakes",
        "follow_up_questions",
        mode="before",
    )
    @classmethod
    def clean_lists(cls, v: Any) -> List[str]:
        return _clean_str_list(v)


class InterviewPrepPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    questions: List[PrepQuestionItem] = Field(default_factory=list)
    project_questions: List[PrepQuestionItem] = Field(default_factory=list)
    preparation_tips: List[str] = Field(default_factory=list)

    @field_validator("preparation_tips", mode="before")
    @classmethod
    def clean_tips(cls, v: Any) -> List[str]:
        return _clean_str_list(v)


class OpeningTurnPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    welcome_message: str
    first_question: str
    question_topic: str = "Introduction & Role Foundations"
    question_category: str = "Technical Fundamentals"
    question_intent: str = ""
    expected_concepts: List[str] = Field(default_factory=list)
    suggested_time_limit_sec: int = Field(default=300, ge=60, le=1800)

    @field_validator("expected_concepts", mode="before")
    @classmethod
    def clean_exp(cls, v: Any) -> List[str]:
        return _clean_str_list(v)


class CategoryScore(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: int = Field(default=3, ge=1, le=5)
    explanation: str = ""
    evidence: str = ""


class AnswerEvaluation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    technical_knowledge: CategoryScore = Field(default_factory=CategoryScore)
    problem_solving: CategoryScore = Field(default_factory=CategoryScore)
    communication: CategoryScore = Field(default_factory=CategoryScore)
    conceptual_clarity: CategoryScore = Field(default_factory=CategoryScore)
    project_understanding: CategoryScore = Field(default_factory=CategoryScore)
    role_relevance: CategoryScore = Field(default_factory=CategoryScore)
    coding_quality: Optional[CategoryScore] = None
    system_design_thinking: Optional[CategoryScore] = None
    behavioral_reasoning: Optional[CategoryScore] = None
    # Backward-compatible mirror for legacy consumers
    communication_clarity: Optional[CategoryScore] = None
    correct_reasoning: List[str] = Field(default_factory=list)
    incorrect_concepts: List[str] = Field(default_factory=list)
    missing_concepts: List[str] = Field(default_factory=list)
    suggested_improvement: str = ""
    stronger_answer_example: str = ""
    topics_to_revise: List[str] = Field(default_factory=list)

    @field_validator("correct_reasoning", "incorrect_concepts", "missing_concepts", "topics_to_revise", mode="before")
    @classmethod
    def clean_eval_lists(cls, v: Any) -> List[str]:
        return _clean_str_list(v)


class InterviewerTurnResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    evaluation: AnswerEvaluation = Field(default_factory=AnswerEvaluation)
    decision: Literal["follow_up", "clarify", "next_question", "wrap_up"] = "next_question"
    interviewer_reply: str = ""
    next_question: Optional[str] = None
    next_topic: Optional[str] = None
    next_round: Optional[str] = None
    next_question_intent: Optional[str] = None
    adapted_difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"


class FollowUpResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    follow_up_question: str
    topic: str = "Follow-up Clarification"
    rationale: str = ""


class FinalReportNarrative(BaseModel):
    model_config = ConfigDict(extra="ignore")

    technical_knowledge_gaps: List[str] = Field(default_factory=list)
    incorrect_concepts: List[str] = Field(default_factory=list)
    communication_suggestions: List[str] = Field(default_factory=list)
    coding_feedback: str = ""
    system_design_feedback: str = ""
    project_feedback: str = ""
    revision_topics: List[str] = Field(default_factory=list)
    learning_roadmap: List[str] = Field(default_factory=list)
    next_practice_plan: str = ""
    interviewer_notes: str = ""

    @field_validator(
        "technical_knowledge_gaps",
        "incorrect_concepts",
        "communication_suggestions",
        "revision_topics",
        "learning_roadmap",
        mode="before",
    )
    @classmethod
    def clean_report_lists(cls, v: Any) -> List[str]:
        return _clean_str_list(v)
