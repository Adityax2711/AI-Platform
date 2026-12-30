"""Pydantic v2 schemas for HireAI Interview Preparation & Live Mock Interview."""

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

SENIORITY_LEVELS = ("Fresher", "Internship", "Junior", "Mid-level", "Senior")
DIFFICULTY_LEVELS = ("Easy", "Medium", "Hard", "Mixed")
INTERVIEW_TYPES = ("Technical", "HR", "Behavioural", "Project-based", "System Design", "Mixed")
DURATION_QUESTION_TARGETS = {
    15: 4,
    30: 6,
    45: 8,
    60: 10,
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
    """Validated configuration for Interview Preparation or Live Mock Interview."""

    model_config = ConfigDict(extra="ignore")

    role: str = "Software Engineer"
    custom_role: Optional[str] = None
    seniority: Literal["Fresher", "Internship", "Junior", "Mid-level", "Senior"] = "Junior"
    difficulty: Literal["Easy", "Medium", "Hard", "Mixed"] = "Medium"
    interview_type: Literal["Technical", "HR", "Behavioural", "Project-based", "System Design", "Mixed"] = "Mixed"
    duration_minutes: Literal[15, 30, 45, 60] = 30
    coaching_mode: bool = False
    job_description: Optional[str] = None
    project_details: Optional[str] = None
    resume_id: Optional[str] = None

    @field_validator("role", "custom_role", "job_description", "project_details", "resume_id", mode="before")
    @classmethod
    def sanitize_strings(cls, v: Any) -> Optional[str]:
        return _clean_str(v)

    def resolved_role(self) -> str:
        if self.role == "Custom" and self.custom_role:
            return self.custom_role[:100]
        return (self.role or "Software Engineer")[:100]

    def target_question_count(self) -> int:
        return DURATION_QUESTION_TARGETS.get(self.duration_minutes, 6)


class CodingDetails(BaseModel):
    model_config = ConfigDict(extra="ignore")

    problem_statement: Optional[str] = None
    approach: Optional[str] = None
    sample_code: Optional[str] = None
    time_complexity: Optional[str] = None
    space_complexity: Optional[str] = None
    explanation: Optional[str] = None


class PrepQuestionItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: str = "Technical"
    difficulty: str = "Medium"
    question: str
    why_asked: str = ""
    key_concepts: List[str] = Field(default_factory=list)
    sample_answer: str = ""
    practical_example: str = ""
    common_mistakes: List[str] = Field(default_factory=list)
    follow_up_questions: List[str] = Field(default_factory=list)
    coding_details: Optional[CodingDetails] = None

    @field_validator("key_concepts", "common_mistakes", "follow_up_questions", mode="before")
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
    question_category: str = "Technical"


class CategoryScore(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: int = Field(default=3, ge=1, le=5)
    explanation: str = ""
    evidence: str = ""


class AnswerEvaluation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    technical_knowledge: CategoryScore = Field(default_factory=CategoryScore)
    problem_solving: CategoryScore = Field(default_factory=CategoryScore)
    communication_clarity: CategoryScore = Field(default_factory=CategoryScore)
    project_understanding: CategoryScore = Field(default_factory=CategoryScore)
    analytical_thinking: CategoryScore = Field(default_factory=CategoryScore)
    role_relevance: CategoryScore = Field(default_factory=CategoryScore)
    missing_concepts: List[str] = Field(default_factory=list)
    suggested_improvement: str = ""
    stronger_answer_example: str = ""

    @field_validator("missing_concepts", mode="before")
    @classmethod
    def clean_missing(cls, v: Any) -> List[str]:
        return _clean_str_list(v)


class InterviewerTurnResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    evaluation: AnswerEvaluation = Field(default_factory=AnswerEvaluation)
    decision: Literal["follow_up", "clarify", "next_question", "wrap_up"] = "next_question"
    interviewer_reply: str = ""
    next_question: Optional[str] = None
    next_topic: Optional[str] = None
    adapted_difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"


class FollowUpResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    follow_up_question: str
    topic: str = "Follow-up Clarification"
    rationale: str = ""


class FinalReportNarrative(BaseModel):
    model_config = ConfigDict(extra="ignore")

    technical_knowledge_gaps: List[str] = Field(default_factory=list)
    communication_suggestions: List[str] = Field(default_factory=list)
    project_feedback: str = ""
    revision_topics: List[str] = Field(default_factory=list)
    next_practice_plan: str = ""
    interviewer_notes: str = ""

    @field_validator("technical_knowledge_gaps", "communication_suggestions", "revision_topics", mode="before")
    @classmethod
    def clean_report_lists(cls, v: Any) -> List[str]:
        return _clean_str_list(v)
