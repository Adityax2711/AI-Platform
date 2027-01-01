"""Role Competency Benchmark Engine — Skill Gap Analysis (Phase 1).

Provides a normalized, versioned, SQLite-backed Role Competency Benchmark Engine
covering all 11 supported HireAI engineering/data roles plus an extension-ready
Custom Role specification (with zero fabricated benchmark data).

Highlights:
  - Pydantic v2 validation for every benchmark row and role definition
  - Normalized SQLite schema with safe migrations and idempotent seeding
  - Never overwrites recruiter-customized rows (is_customized = 1)
  - Seniority-scaled proficiency expectations (1=Beginner .. 5=Expert)
  - Deterministic importance + Must Have/Preferred weighting normalized to 1.0
  - Read-only public competency catalog (no candidate PII, no LLM calls)
"""

import contextlib
import datetime
import os
import re
import sqlite3
import tempfile
from typing import Any, Dict, List, Literal, Optional, Tuple
from urllib.parse import unquote

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ════════════════════════════════════════════════════════════════════════
# CONSTANTS & SCALES
# ════════════════════════════════════════════════════════════════════════

BENCHMARK_VERSION = "1.0.0"
SCHEMA_MIGRATION_VERSION = "v1_skill_benchmarks"
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROFICIENCY_SCALE: Dict[int, str] = {
    1: "Beginner",
    2: "Basic",
    3: "Intermediate",
    4: "Advanced",
    5: "Expert",
}

SENIORITY_LEVELS: Tuple[str, ...] = (
    "Fresher / Graduate",
    "Junior",
    "Mid-Level",
    "Senior",
)

SENIORITY_SLUGS: Dict[str, str] = {
    "fresher": "Fresher / Graduate",
    "fresher / graduate": "Fresher / Graduate",
    "fresher-graduate": "Fresher / Graduate",
    "fresher_graduate": "Fresher / Graduate",
    "graduate": "Fresher / Graduate",
    "junior": "Junior",
    "mid": "Mid-Level",
    "mid-level": "Mid-Level",
    "mid_level": "Mid-Level",
    "mid level": "Mid-Level",
    "senior": "Senior",
}

SKILL_CATEGORIES: Tuple[str, ...] = (
    "Programming",
    "Computer Science Fundamentals",
    "AI/ML",
    "Backend",
    "Frontend",
    "Database",
    "Cloud and DevOps",
    "Security",
    "Domain Knowledge",
    "Communication",
)

SKILL_TYPES: Tuple[str, ...] = ("Must Have", "Preferred")
IMPORTANCE_LEVELS: Tuple[str, ...] = ("Critical", "High", "Medium", "Low")

IMPORTANCE_BASE_WEIGHTS: Dict[str, float] = {
    "Critical": 4.0,
    "High": 3.0,
    "Medium": 2.0,
    "Low": 1.0,
}

SKILL_TYPE_MULTIPLIERS: Dict[str, float] = {
    "Must Have": 1.4,
    "Preferred": 0.75,
}


# ════════════════════════════════════════════════════════════════════════
# DOMAIN ERROR & PYDANTIC V2 SCHEMAS
# ════════════════════════════════════════════════════════════════════════

class BenchmarkError(Exception):
    """Safe domain exception carrying an HTTP status code and error code."""

    def __init__(self, message: str, status_code: int = 400, error_code: str = "benchmark_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


class RoleCompetencyItem(BaseModel):
    """Validated schema for a single role-seniority competency benchmark entry."""

    model_config = ConfigDict(extra="ignore")

    role_id: str = Field(..., min_length=2, max_length=64)
    role_name: str = Field(..., min_length=2, max_length=100)
    role_description: str = Field(..., min_length=5, max_length=500)
    skill_category: Literal[
        "Programming",
        "Computer Science Fundamentals",
        "AI/ML",
        "Backend",
        "Frontend",
        "Database",
        "Cloud and DevOps",
        "Security",
        "Domain Knowledge",
        "Communication",
    ]
    skill_name: str = Field(..., min_length=1, max_length=100)
    skill_type: Literal["Must Have", "Preferred"]
    required_proficiency: int = Field(..., ge=1, le=5)
    importance: Literal["Critical", "High", "Medium", "Low"]
    weight: float = Field(..., gt=0.0, le=1.0)
    seniority_level: Literal["Fresher / Graduate", "Junior", "Mid-Level", "Senior"]
    benchmark_version: str = Field(default=BENCHMARK_VERSION, min_length=1, max_length=32)
    active_status: bool = True

    @field_validator("role_id")
    @classmethod
    def validate_role_id(cls, v: str) -> str:
        s = v.strip().lower()
        if not re.match(r"^[a-z0-9_]+$", s):
            raise ValueError("role_id must contain only lowercase letters, numbers, and underscores.")
        return s

    @field_validator("role_name", "role_description", "skill_name")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split()).strip()


class CustomRoleBenchmarkSpec(BaseModel):
    """Extension-ready validated contract for future custom role benchmarks.

    Phase 1 intentionally does NOT populate arbitrary skills for custom roles.
    """

    model_config = ConfigDict(extra="forbid")

    role_id: str = Field(..., min_length=2, max_length=64)
    role_name: str = Field(..., min_length=2, max_length=100)
    role_description: str = Field(..., min_length=5, max_length=500)
    seniority_level: Literal["Fresher / Graduate", "Junior", "Mid-Level", "Senior"]
    skills: List[RoleCompetencyItem] = Field(default_factory=list)


# ════════════════════════════════════════════════════════════════════════
# ROLE DEFINITIONS & SEED BENCHMARK MATRIX
# Tuple schema per skill:
#   (skill_name, skill_category, skill_type, importance, (fresher, junior, mid, senior))
# ════════════════════════════════════════════════════════════════════════

SkillSeedTuple = Tuple[str, str, str, str, Tuple[int, int, int, int]]

ROLE_SEED_DATA: List[Dict[str, Any]] = [
    {
        "role_id": "ai_engineer",
        "role_name": "AI Engineer",
        "role_description": "Designs, integrates, evaluates, and deploys production AI/LLM systems, RAG pipelines, and intelligent agent workflows.",
        "skills": [
            ("Python", "Programming", "Must Have", "Critical", (3, 4, 4, 5)),
            ("Data Structures and Algorithms", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 4)),
            ("Machine Learning", "AI/ML", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Deep Learning", "AI/ML", "Must Have", "High", (2, 3, 4, 4)),
            ("NLP", "AI/ML", "Must Have", "High", (2, 3, 4, 4)),
            ("Transformers", "AI/ML", "Must Have", "High", (2, 3, 4, 5)),
            ("LLM Architecture", "AI/ML", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Prompt Engineering", "AI/ML", "Must Have", "High", (3, 3, 4, 5)),
            ("RAG", "AI/ML", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Embeddings", "AI/ML", "Must Have", "High", (2, 3, 4, 4)),
            ("Vector Databases", "Database", "Must Have", "High", (2, 3, 4, 4)),
            ("AI Agents", "AI/ML", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Model Evaluation", "AI/ML", "Must Have", "High", (2, 3, 4, 5)),
            ("API Development", "Backend", "Must Have", "High", (2, 3, 4, 4)),
            ("Docker", "Cloud and DevOps", "Preferred", "Medium", (1, 2, 3, 4)),
            ("AI Deployment", "Cloud and DevOps", "Preferred", "Medium", (1, 2, 3, 4)),
        ],
    },
    {
        "role_id": "machine_learning_engineer",
        "role_name": "Machine Learning Engineer",
        "role_description": "Builds, optimizes, productionizes, and monitors scalable machine learning models and automated ML pipelines.",
        "skills": [
            ("Python", "Programming", "Must Have", "Critical", (3, 4, 4, 5)),
            ("NumPy", "Programming", "Must Have", "High", (3, 3, 4, 4)),
            ("Pandas", "Programming", "Must Have", "High", (3, 3, 4, 4)),
            ("Statistics", "Domain Knowledge", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Machine Learning", "AI/ML", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Feature Engineering", "AI/ML", "Must Have", "High", (2, 3, 4, 5)),
            ("Model Evaluation", "AI/ML", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Deep Learning", "AI/ML", "Must Have", "High", (2, 3, 4, 4)),
            ("Model Optimization", "AI/ML", "Must Have", "High", (1, 2, 4, 5)),
            ("ML Pipelines", "Cloud and DevOps", "Must Have", "High", (1, 2, 4, 5)),
            ("MLOps", "Cloud and DevOps", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Model Deployment", "Cloud and DevOps", "Must Have", "High", (1, 2, 4, 5)),
            ("Monitoring", "Cloud and DevOps", "Preferred", "Medium", (1, 2, 3, 4)),
        ],
    },
    {
        "role_id": "python_developer",
        "role_name": "Python Developer",
        "role_description": "Develops clean, reliable, testable backend services, automation tools, and REST APIs using modern Python ecosystems.",
        "skills": [
            ("Python Fundamentals", "Programming", "Must Have", "Critical", (3, 3, 4, 5)),
            ("OOP", "Computer Science Fundamentals", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Data Structures", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 4)),
            ("Decorators", "Programming", "Must Have", "Medium", (2, 3, 4, 4)),
            ("Generators", "Programming", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Exception Handling", "Programming", "Must Have", "High", (3, 3, 4, 5)),
            ("Multithreading", "Computer Science Fundamentals", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Async Programming", "Programming", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Flask", "Backend", "Must Have", "High", (2, 3, 4, 5)),
            ("FastAPI", "Backend", "Preferred", "Medium", (1, 2, 3, 4)),
            ("REST APIs", "Backend", "Must Have", "Critical", (2, 3, 4, 5)),
            ("SQL", "Database", "Must Have", "High", (2, 3, 4, 4)),
            ("Testing", "Computer Science Fundamentals", "Must Have", "High", (2, 2, 3, 4)),
            ("Debugging", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 5)),
        ],
    },
    {
        "role_id": "backend_developer",
        "role_name": "Backend Developer",
        "role_description": "Architects resilient APIs, relational/cache data layers, security controls, and scalable distributed backend services.",
        "skills": [
            ("Python or Java", "Programming", "Must Have", "Critical", (3, 3, 4, 5)),
            ("REST APIs", "Backend", "Must Have", "Critical", (2, 3, 4, 5)),
            ("HTTP", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 4)),
            ("Authentication", "Security", "Must Have", "Critical", (2, 3, 4, 5)),
            ("SQL", "Database", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Database Design", "Database", "Must Have", "High", (2, 3, 4, 5)),
            ("Indexing", "Database", "Must Have", "High", (1, 2, 4, 5)),
            ("Caching", "Backend", "Must Have", "High", (1, 2, 4, 5)),
            ("Redis", "Database", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Microservices", "Backend", "Preferred", "High", (1, 2, 3, 5)),
            ("Concurrency", "Computer Science Fundamentals", "Must Have", "High", (1, 2, 4, 5)),
            ("Distributed Systems", "Backend", "Preferred", "Medium", (1, 2, 3, 5)),
            ("API Security", "Security", "Must Have", "High", (2, 3, 4, 5)),
            ("Docker", "Cloud and DevOps", "Preferred", "Medium", (1, 2, 3, 4)),
            ("System Design", "Backend", "Must Have", "High", (1, 2, 4, 5)),
        ],
    },
    {
        "role_id": "software_engineer",
        "role_name": "Software Engineer",
        "role_description": "Builds maintainable, high-quality software grounded in core CS fundamentals, testing discipline, and scalable system design.",
        "skills": [
            ("DSA", "Computer Science Fundamentals", "Must Have", "Critical", (3, 3, 4, 5)),
            ("OOP", "Computer Science Fundamentals", "Must Have", "Critical", (2, 3, 4, 5)),
            ("DBMS", "Database", "Must Have", "High", (2, 3, 4, 4)),
            ("SQL", "Database", "Must Have", "High", (2, 3, 4, 4)),
            ("Operating Systems", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 4)),
            ("Computer Networks", "Computer Science Fundamentals", "Must Have", "Medium", (2, 2, 3, 4)),
            ("Programming Fundamentals", "Programming", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Software Design", "Computer Science Fundamentals", "Must Have", "High", (1, 2, 4, 5)),
            ("Debugging", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 5)),
            ("Testing", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 4)),
            ("System Design", "Backend", "Preferred", "High", (1, 2, 3, 5)),
            ("Git", "Cloud and DevOps", "Must Have", "High", (2, 3, 4, 4)),
        ],
    },
    {
        "role_id": "full_stack_developer",
        "role_name": "Full Stack Developer",
        "role_description": "Delivers cohesive end-to-end web products across modern UI architecture, API engineering, data storage, and deployment.",
        "skills": [
            ("HTML", "Frontend", "Must Have", "High", (3, 3, 4, 4)),
            ("CSS", "Frontend", "Must Have", "High", (3, 3, 4, 4)),
            ("JavaScript", "Programming", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Frontend Development", "Frontend", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Backend Development", "Backend", "Must Have", "Critical", (2, 3, 4, 5)),
            ("REST APIs", "Backend", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Database Design", "Database", "Must Have", "High", (2, 3, 4, 5)),
            ("Authentication", "Security", "Must Have", "High", (2, 3, 4, 5)),
            ("State Management", "Frontend", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Web Security", "Security", "Must Have", "High", (2, 3, 4, 5)),
            ("Performance Optimization", "Frontend", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Git", "Cloud and DevOps", "Must Have", "High", (2, 3, 4, 4)),
            ("Deployment", "Cloud and DevOps", "Preferred", "Medium", (1, 2, 3, 4)),
        ],
    },
    {
        "role_id": "java_developer",
        "role_name": "Java Developer",
        "role_description": "Engineers high-throughput enterprise JVM applications and microservices with Spring Boot, Hibernate, and SQL.",
        "skills": [
            ("Core Java", "Programming", "Must Have", "Critical", (3, 3, 4, 5)),
            ("OOP", "Computer Science Fundamentals", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Collections Framework", "Programming", "Must Have", "High", (2, 3, 4, 5)),
            ("Exception Handling", "Programming", "Must Have", "High", (2, 3, 4, 4)),
            ("JVM", "Computer Science Fundamentals", "Must Have", "High", (1, 2, 4, 5)),
            ("Multithreading", "Computer Science Fundamentals", "Must Have", "High", (1, 2, 4, 5)),
            ("Synchronization", "Computer Science Fundamentals", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Java Streams", "Programming", "Must Have", "Medium", (2, 3, 4, 4)),
            ("Spring Boot", "Backend", "Must Have", "Critical", (2, 3, 4, 5)),
            ("REST APIs", "Backend", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Hibernate", "Database", "Preferred", "Medium", (1, 2, 3, 4)),
            ("SQL", "Database", "Must Have", "High", (2, 3, 4, 4)),
            ("Microservices", "Backend", "Preferred", "High", (1, 2, 3, 5)),
            ("Testing", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 4)),
        ],
    },
    {
        "role_id": "data_analyst",
        "role_name": "Data Analyst",
        "role_description": "Transforms raw business data into trusted SQL pipelines, visual dashboards, and actionable stakeholder recommendations.",
        "skills": [
            ("SQL", "Database", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Excel", "Domain Knowledge", "Must Have", "High", (3, 3, 4, 4)),
            ("Python", "Programming", "Must Have", "High", (2, 3, 4, 4)),
            ("Pandas", "Programming", "Must Have", "High", (2, 3, 4, 4)),
            ("Statistics", "Domain Knowledge", "Must Have", "High", (2, 3, 4, 5)),
            ("Probability", "Domain Knowledge", "Must Have", "Medium", (2, 2, 3, 4)),
            ("Data Cleaning", "Database", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Data Visualization", "Domain Knowledge", "Must Have", "High", (2, 3, 4, 5)),
            ("Power BI", "Domain Knowledge", "Preferred", "Medium", (2, 2, 3, 4)),
            ("Tableau", "Domain Knowledge", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Business Analytics", "Domain Knowledge", "Must Have", "High", (2, 3, 4, 5)),
            ("Data Interpretation", "Domain Knowledge", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Communication", "Communication", "Must Have", "High", (3, 3, 4, 5)),
        ],
    },
    {
        "role_id": "data_scientist",
        "role_name": "Data Scientist",
        "role_description": "Applies statistical inference, experimentation, machine learning, and storytelling to solve high-impact business problems.",
        "skills": [
            ("Python", "Programming", "Must Have", "Critical", (3, 4, 4, 5)),
            ("NumPy", "Programming", "Must Have", "High", (3, 3, 4, 4)),
            ("Pandas", "Programming", "Must Have", "High", (3, 3, 4, 5)),
            ("Statistics", "Domain Knowledge", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Probability", "Domain Knowledge", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Hypothesis Testing", "Domain Knowledge", "Must Have", "High", (2, 3, 4, 5)),
            ("Machine Learning", "AI/ML", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Feature Engineering", "AI/ML", "Must Have", "High", (2, 3, 4, 5)),
            ("Model Evaluation", "AI/ML", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Deep Learning", "AI/ML", "Preferred", "Medium", (1, 2, 3, 4)),
            ("A/B Testing", "Domain Knowledge", "Preferred", "High", (1, 2, 3, 5)),
            ("Data Visualization", "Domain Knowledge", "Must Have", "High", (2, 3, 4, 4)),
            ("Business Problem Solving", "Communication", "Must Have", "High", (2, 3, 4, 5)),
        ],
    },
    {
        "role_id": "devops_engineer",
        "role_name": "DevOps Engineer",
        "role_description": "Automates CI/CD delivery, cloud infrastructure, container orchestration, observability, and production reliability.",
        "skills": [
            ("Linux", "Cloud and DevOps", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Networking", "Computer Science Fundamentals", "Must Have", "High", (2, 3, 4, 5)),
            ("Git", "Cloud and DevOps", "Must Have", "High", (3, 3, 4, 4)),
            ("Shell Scripting", "Programming", "Must Have", "High", (2, 3, 4, 4)),
            ("CI/CD", "Cloud and DevOps", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Docker", "Cloud and DevOps", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Kubernetes", "Cloud and DevOps", "Must Have", "High", (1, 2, 4, 5)),
            ("Cloud Platforms", "Cloud and DevOps", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Terraform", "Cloud and DevOps", "Preferred", "High", (1, 2, 3, 5)),
            ("Infrastructure as Code", "Cloud and DevOps", "Must Have", "High", (1, 2, 4, 5)),
            ("Monitoring", "Cloud and DevOps", "Must Have", "High", (2, 3, 4, 5)),
            ("Logging", "Cloud and DevOps", "Must Have", "High", (2, 3, 4, 4)),
            ("Security", "Security", "Must Have", "High", (2, 3, 4, 5)),
            ("Reliability Engineering", "Cloud and DevOps", "Preferred", "Medium", (1, 2, 3, 5)),
        ],
    },
    {
        "role_id": "blockchain_developer",
        "role_name": "Blockchain Developer",
        "role_description": "Builds secure smart contracts, EVM-compatible decentralized protocols, cryptographic workflows, and Web3 integrations.",
        "skills": [
            ("Blockchain Fundamentals", "Domain Knowledge", "Must Have", "Critical", (3, 3, 4, 5)),
            ("Cryptography", "Security", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Hashing", "Security", "Must Have", "High", (2, 3, 4, 4)),
            ("Consensus Algorithms", "Domain Knowledge", "Must Have", "High", (2, 3, 4, 5)),
            ("Ethereum", "Domain Knowledge", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Solidity", "Programming", "Must Have", "Critical", (2, 3, 4, 5)),
            ("Smart Contracts", "Domain Knowledge", "Must Have", "Critical", (2, 3, 4, 5)),
            ("EVM", "Domain Knowledge", "Must Have", "High", (1, 2, 4, 5)),
            ("Gas Optimization", "Domain Knowledge", "Preferred", "High", (1, 2, 3, 5)),
            ("Smart Contract Security", "Security", "Must Have", "Critical", (2, 3, 4, 5)),
            ("DeFi", "Domain Knowledge", "Preferred", "Medium", (1, 2, 3, 4)),
            ("Web3 Integration", "Frontend", "Must Have", "High", (2, 3, 4, 4)),
            ("Wallet Authentication", "Security", "Preferred", "Medium", (2, 2, 3, 4)),
            ("Blockchain Architecture", "Backend", "Preferred", "High", (1, 2, 3, 5)),
        ],
    },
]

CUSTOM_ROLE_RECORD: Dict[str, Any] = {
    "role_id": "custom_role",
    "role_name": "Custom Role",
    "role_description": "Future-compatible custom role slot. No arbitrary benchmark skills are generated in Phase 1.",
    "is_custom": True,
    "skills": [],
}


# ════════════════════════════════════════════════════════════════════════
# WEIGHTING & NORMALIZATION
# ════════════════════════════════════════════════════════════════════════

def compute_raw_weight(importance: str, skill_type: str) -> float:
    """Compute unnormalized deterministic weight favoring Must Have + high importance."""
    base = IMPORTANCE_BASE_WEIGHTS[importance]
    mult = SKILL_TYPE_MULTIPLIERS[skill_type]
    return round(base * mult, 6)


def normalize_skill_weights(skills: List[SkillSeedTuple]) -> List[Tuple[SkillSeedTuple, float, float]]:
    """Return list of (tuple, raw_weight, normalized_weight) summing exactly to 1.0."""
    if not skills:
        return []
    raws = [compute_raw_weight(s[3], s[2]) for s in skills]
    total = sum(raws)
    if total <= 0:
        raise ValueError("Total raw benchmark weight must be positive.")
    normed = [round(r / total, 6) for r in raws]
    # Reconcile any floating-point rounding drift onto the highest-weight entry
    drift = round(1.0 - sum(normed), 6)
    if drift != 0.0:
        max_idx = max(range(len(normed)), key=lambda i: normed[i])
        normed[max_idx] = round(normed[max_idx] + drift, 6)
    return list(zip(skills, raws, normed))


# ════════════════════════════════════════════════════════════════════════
# SQLITE PERSISTENCE, MIGRATIONS & IDEMPOTENT SEEDING
# ════════════════════════════════════════════════════════════════════════

def _resolve_db_path() -> str:
    custom = (os.getenv("BENCHMARK_DB_PATH") or "").strip()
    if custom:
        return custom
    if os.getenv("VERCEL"):
        return os.path.join(tempfile.gettempdir(), "hireai_benchmarks.db")
    data_dir = os.path.join(_BASE_DIR, "data")
    try:
        os.makedirs(data_dir, exist_ok=True)
        return os.path.join(data_dir, "hireai_benchmarks.db")
    except OSError:
        return os.path.join(tempfile.gettempdir(), "hireai_benchmarks.db")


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


def run_migrations_and_seed(force_seed: bool = False) -> Dict[str, int]:
    """Create normalized tables safely and idempotently seed benchmark v1.0.0.

    Never overwrites existing recruiter-customized rows (is_customized = 1).
    """
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    inserted_roles = 0
    inserted_skills = 0

    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS competency_roles (
                role_id TEXT PRIMARY KEY,
                role_name TEXT NOT NULL,
                role_description TEXT NOT NULL,
                is_custom INTEGER NOT NULL DEFAULT 0,
                benchmark_version TEXT NOT NULL,
                active_status INTEGER NOT NULL DEFAULT 1,
                is_customized INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS role_competency_benchmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role_id TEXT NOT NULL,
                seniority_level TEXT NOT NULL,
                skill_category TEXT NOT NULL,
                skill_name TEXT NOT NULL,
                skill_type TEXT NOT NULL,
                required_proficiency INTEGER NOT NULL CHECK(required_proficiency BETWEEN 1 AND 5),
                importance TEXT NOT NULL,
                raw_weight REAL NOT NULL CHECK(raw_weight > 0),
                weight REAL NOT NULL CHECK(weight > 0 AND weight <= 1.0),
                benchmark_version TEXT NOT NULL,
                active_status INTEGER NOT NULL DEFAULT 1,
                is_customized INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (role_id) REFERENCES competency_roles(role_id) ON DELETE CASCADE,
                UNIQUE(role_id, seniority_level, skill_name, benchmark_version)
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_rcb_role_seniority
            ON role_competency_benchmarks (role_id, seniority_level, active_status)
            """
        )

        # Idempotent migration record
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (?, ?)",
            (SCHEMA_MIGRATION_VERSION, now_iso),
        )

        # Check fast-path when already seeded (still safe on force_seed)
        existing_roles_count = conn.execute("SELECT COUNT(*) FROM competency_roles").fetchone()[0]
        if existing_roles_count >= len(ROLE_SEED_DATA) + 1 and not force_seed:
            conn.commit()
            return {"inserted_roles": 0, "inserted_skills": 0}

        all_roles = [*ROLE_SEED_DATA, CUSTOM_ROLE_RECORD]
        for role_def in all_roles:
            rid = role_def["role_id"]
            is_custom = 1 if role_def.get("is_custom") else 0

            cur = conn.execute(
                """
                INSERT OR IGNORE INTO competency_roles (
                    role_id, role_name, role_description, is_custom,
                    benchmark_version, active_status, is_customized, updated_at
                ) VALUES (?, ?, ?, ?, ?, 1, 0, ?)
                """,
                (rid, role_def["role_name"], role_def["role_description"], is_custom, BENCHMARK_VERSION, now_iso),
            )
            if cur.rowcount:
                inserted_roles += 1

            skills: List[SkillSeedTuple] = role_def["skills"]
            if not skills:
                continue

            weighted_skills = normalize_skill_weights(skills)
            for sen_idx, seniority in enumerate(SENIORITY_LEVELS):
                for (skill_name, category, skill_type, importance, prof_tuple), raw_w, norm_w in weighted_skills:
                    req_prof = int(prof_tuple[sen_idx])
                    # Validate via Pydantic before persisting
                    validated = RoleCompetencyItem(
                        role_id=rid,
                        role_name=role_def["role_name"],
                        role_description=role_def["role_description"],
                        skill_category=category,
                        skill_name=skill_name,
                        skill_type=skill_type,
                        required_proficiency=req_prof,
                        importance=importance,
                        weight=norm_w,
                        seniority_level=seniority,
                        benchmark_version=BENCHMARK_VERSION,
                        active_status=True,
                    )
                    cur_s = conn.execute(
                        """
                        INSERT OR IGNORE INTO role_competency_benchmarks (
                            role_id, seniority_level, skill_category, skill_name,
                            skill_type, required_proficiency, importance,
                            raw_weight, weight, benchmark_version, active_status, is_customized
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0)
                        """,
                        (
                            validated.role_id,
                            validated.seniority_level,
                            validated.skill_category,
                            validated.skill_name,
                            validated.skill_type,
                            validated.required_proficiency,
                            validated.importance,
                            raw_w,
                            validated.weight,
                            validated.benchmark_version,
                        ),
                    )
                    if cur_s.rowcount:
                        inserted_skills += 1

        conn.commit()

    return {"inserted_roles": inserted_roles, "inserted_skills": inserted_skills}


_SEED_INITIALIZED = False


def ensure_initialized() -> None:
    """Lazy one-time safe migration and idempotent seeding."""
    global _SEED_INITIALIZED
    if not _SEED_INITIALIZED:
        run_migrations_and_seed(force_seed=False)
        _SEED_INITIALIZED = True


# ════════════════════════════════════════════════════════════════════════
# PUBLIC QUERY HELPERS
# ════════════════════════════════════════════════════════════════════════

def normalize_role_id(raw_role_id: str) -> str:
    s = unquote(raw_role_id or "").strip().lower()
    s = re.sub(r"[\s\-]+", "_", s)
    return s


def normalize_seniority(raw_seniority: str) -> str:
    decoded = " ".join(unquote(raw_seniority or "").strip().lower().split())
    if decoded not in SENIORITY_SLUGS:
        raise BenchmarkError(
            f"Unsupported seniority level. Valid options: {', '.join(SENIORITY_LEVELS)}.",
            status_code=400,
            error_code="invalid_seniority",
        )
    return SENIORITY_SLUGS[decoded]


def list_supported_roles() -> Dict[str, Any]:
    """Return all active supported roles plus scale/taxonomy metadata."""
    ensure_initialized()
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT r.role_id, r.role_name, r.role_description, r.is_custom,
                   r.benchmark_version, r.active_status,
                   COUNT(DISTINCT CASE WHEN b.active_status = 1 THEN b.skill_name END) AS skill_count
            FROM competency_roles r
            LEFT JOIN role_competency_benchmarks b
                ON b.role_id = r.role_id AND b.benchmark_version = r.benchmark_version
            WHERE r.active_status = 1
            GROUP BY r.role_id
            ORDER BY r.is_custom ASC, r.role_name ASC
            """
        ).fetchall()

    roles = [
        {
            "role_id": row["role_id"],
            "role_name": row["role_name"],
            "role_description": row["role_description"],
            "is_custom": bool(row["is_custom"]),
            "benchmarks_available": int(row["skill_count"]) > 0,
            "skill_count": int(row["skill_count"]),
            "benchmark_version": row["benchmark_version"],
            "active_status": bool(row["active_status"]),
        }
        for row in rows
    ]

    return {
        "benchmark_version": BENCHMARK_VERSION,
        "roles": roles,
        "seniority_levels": list(SENIORITY_LEVELS),
        "proficiency_scale": {str(k): v for k, v in PROFICIENCY_SCALE.items()},
        "skill_categories": list(SKILL_CATEGORIES),
        "skill_types": list(SKILL_TYPES),
        "importance_levels": list(IMPORTANCE_LEVELS),
    }


def _fetch_role_row(conn: sqlite3.Connection, role_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM competency_roles WHERE role_id = ? AND active_status = 1",
        (role_id,),
    ).fetchone()
    if not row:
        raise BenchmarkError(
            "Requested job role was not found in the competency benchmark catalog.",
            status_code=404,
            error_code="invalid_role_id",
        )
    return row


def get_role_benchmark_overview(raw_role_id: str) -> Dict[str, Any]:
    """Return available benchmark summary across all seniority levels for a role."""
    ensure_initialized()
    role_id = normalize_role_id(raw_role_id)
    with _get_conn() as conn:
        role_row = _fetch_role_row(conn, role_id)
        is_custom = bool(role_row["is_custom"])

        summaries: List[Dict[str, Any]] = []
        if not is_custom:
            for sen in SENIORITY_LEVELS:
                rows = conn.execute(
                    """
                    SELECT skill_type, skill_category, required_proficiency, weight
                    FROM role_competency_benchmarks
                    WHERE role_id = ? AND seniority_level = ? AND active_status = 1
                    """,
                    (role_id, sen),
                ).fetchall()
                if not rows:
                    continue
                must_have = sum(1 for r in rows if r["skill_type"] == "Must Have")
                preferred = len(rows) - must_have
                avg_prof = round(sum(int(r["required_proficiency"]) for r in rows) / len(rows), 2)
                weight_sum = round(sum(float(r["weight"]) for r in rows), 4)
                summaries.append({
                    "seniority_level": sen,
                    "total_skills": len(rows),
                    "must_have_count": must_have,
                    "preferred_count": preferred,
                    "avg_required_proficiency": avg_prof,
                    "weight_sum": weight_sum,
                })

    return {
        "role_id": role_row["role_id"],
        "role_name": role_row["role_name"],
        "role_description": role_row["role_description"],
        "is_custom": is_custom,
        "benchmarks_available": len(summaries) > 0,
        "benchmark_version": role_row["benchmark_version"],
        "active_status": bool(role_row["active_status"]),
        "seniority_levels": list(SENIORITY_LEVELS) if not is_custom else [],
        "seniority_summaries": summaries,
        "message": (
            "Custom role extension slot ready. No arbitrary benchmark data is generated in Phase 1."
            if is_custom
            else None
        ),
    }


def get_role_seniority_benchmark(
    raw_role_id: str,
    raw_seniority: str,
    skill_category: Optional[str] = None,
    skill_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Return validated, normalized benchmark skills for (role_id, seniority)."""
    ensure_initialized()
    role_id = normalize_role_id(raw_role_id)
    seniority = normalize_seniority(raw_seniority)

    with _get_conn() as conn:
        role_row = _fetch_role_row(conn, role_id)
        is_custom = bool(role_row["is_custom"])

        if is_custom:
            return {
                "role_id": role_row["role_id"],
                "role_name": role_row["role_name"],
                "role_description": role_row["role_description"],
                "seniority_level": seniority,
                "is_custom": True,
                "benchmarks_available": False,
                "benchmark_version": role_row["benchmark_version"],
                "active_status": bool(role_row["active_status"]),
                "available_categories": [],
                "summary": {
                    "total_skills": 0,
                    "filtered_skills": 0,
                    "must_have_count": 0,
                    "preferred_count": 0,
                    "must_have_weight_pct": 0.0,
                    "preferred_weight_pct": 0.0,
                    "weight_sum": 0.0,
                },
                "skills": [],
                "message": "Custom Role is reserved as a validated extension point. No arbitrary benchmarks are generated in Phase 1.",
            }

        all_rows = conn.execute(
            """
            SELECT *
            FROM role_competency_benchmarks
            WHERE role_id = ? AND seniority_level = ? AND active_status = 1
            ORDER BY
                CASE WHEN skill_type = 'Must Have' THEN 0 ELSE 1 END,
                weight DESC,
                skill_name ASC
            """,
            (role_id, seniority),
        ).fetchall()

    all_items: List[Dict[str, Any]] = []
    available_categories: List[str] = []
    seen_cats = set()
    for r in all_rows:
        item = RoleCompetencyItem(
            role_id=r["role_id"],
            role_name=role_row["role_name"],
            role_description=role_row["role_description"],
            skill_category=r["skill_category"],
            skill_name=r["skill_name"],
            skill_type=r["skill_type"],
            required_proficiency=int(r["required_proficiency"]),
            importance=r["importance"],
            weight=float(r["weight"]),
            seniority_level=r["seniority_level"],
            benchmark_version=r["benchmark_version"],
            active_status=bool(r["active_status"]),
        ).model_dump()
        item["proficiency_label"] = PROFICIENCY_SCALE[item["required_proficiency"]]
        item["weight_pct"] = round(item["weight"] * 100, 1)
        all_items.append(item)
        if item["skill_category"] not in seen_cats:
            seen_cats.add(item["skill_category"])
            available_categories.append(item["skill_category"])

    # Optional server-side filtering (never alters normalized base weights)
    cat_filter = (skill_category or "").strip().lower()
    type_filter = (skill_type or "").strip().lower()
    filtered_items = [
        it for it in all_items
        if (not cat_filter or it["skill_category"].lower() == cat_filter)
        and (not type_filter or it["skill_type"].lower() == type_filter)
    ]

    must_have_items = [it for it in all_items if it["skill_type"] == "Must Have"]
    pref_items = [it for it in all_items if it["skill_type"] == "Preferred"]
    must_w_pct = round(sum(it["weight"] for it in must_have_items) * 100, 1)
    pref_w_pct = round(sum(it["weight"] for it in pref_items) * 100, 1)
    total_w = round(sum(it["weight"] for it in all_items), 4)

    return {
        "role_id": role_row["role_id"],
        "role_name": role_row["role_name"],
        "role_description": role_row["role_description"],
        "seniority_level": seniority,
        "is_custom": False,
        "benchmarks_available": len(all_items) > 0,
        "benchmark_version": role_row["benchmark_version"],
        "active_status": bool(role_row["active_status"]),
        "available_categories": sorted(available_categories),
        "proficiency_scale": {str(k): v for k, v in PROFICIENCY_SCALE.items()},
        "summary": {
            "total_skills": len(all_items),
            "filtered_skills": len(filtered_items),
            "must_have_count": len(must_have_items),
            "preferred_count": len(pref_items),
            "must_have_weight_pct": must_w_pct,
            "preferred_weight_pct": pref_w_pct,
            "weight_sum": total_w,
        },
        "skills": filtered_items,
    }
