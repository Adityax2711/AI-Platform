"""MNC-Level Interview Intelligence Engine.

Centralizes:
  - Structured topic maps for all 11 named roles + safe Custom role topic derivation
  - Company-style interview presets (public-pattern practice simulations, never confidential leaks)
  - Difficulty calibration rules (Easy / Medium / Hard / Adaptive)
  - Seniority-aware Mixed MNC round blueprints (no forced System Design on fresher interviews)
  - Role- and round-specific weighted evaluation rubrics (9 categories)
  - Deterministic question validation & duplicate detection
  - Curated, role-specific fallback question templates when LLM providers are unavailable
"""

import hashlib
import re
from typing import Any, Dict, List, Optional, Set, Tuple

# ════════════════════════════════════════════════════════════════════════
# ROLE-SPECIFIC TOPIC MAPS (ALL 11 NAMED ROLES)
# ════════════════════════════════════════════════════════════════════════

ROLE_TOPIC_MAPS: Dict[str, List[str]] = {
    "AI Engineer": [
        "Python",
        "Data structures and algorithms",
        "Machine learning fundamentals",
        "Deep learning",
        "NLP",
        "LLM architecture",
        "Transformers and attention",
        "Prompt engineering",
        "RAG architecture",
        "Vector databases",
        "Embeddings",
        "AI agents and tool calling",
        "Model evaluation",
        "Hallucination reduction",
        "Fine-tuning",
        "AI deployment",
        "MLOps",
        "API integration",
        "System design for AI applications",
    ],
    "Machine Learning Engineer": [
        "Supervised and unsupervised learning",
        "Regression and classification",
        "Decision trees and ensemble methods",
        "Random Forest",
        "XGBoost concepts",
        "Feature engineering",
        "Bias and variance",
        "Overfitting and regularization",
        "Cross-validation",
        "Model metrics",
        "Deep learning",
        "Model optimization",
        "Model deployment",
        "ML pipelines",
        "Monitoring and drift",
    ],
    "Python Developer": [
        "Python fundamentals",
        "OOP",
        "Data structures",
        "Decorators",
        "Generators",
        "Iterators",
        "Exception handling",
        "Multithreading and multiprocessing",
        "Async programming",
        "Memory management",
        "Flask / FastAPI",
        "REST APIs",
        "Testing",
        "Debugging",
        "Database integration",
    ],
    "Backend Developer": [
        "REST APIs",
        "HTTP and HTTPS",
        "Authentication and authorization",
        "SQL and NoSQL",
        "Database indexing",
        "Transactions",
        "Caching",
        "Redis",
        "Message queues",
        "Microservices",
        "Concurrency",
        "Distributed systems",
        "API security",
        "Scalability",
        "System design",
        "Logging and monitoring",
    ],
    "Software Engineer": [
        "DSA",
        "OOP",
        "Operating systems",
        "Computer networks",
        "DBMS",
        "SQL",
        "Software engineering",
        "Coding and debugging",
        "Design patterns",
        "System design",
        "Testing",
        "Complexity analysis",
        "Behavioral problem solving",
    ],
    "Full Stack Developer": [
        "HTML",
        "CSS",
        "JavaScript",
        "Frontend architecture",
        "DOM",
        "React concepts",
        "Backend APIs",
        "Authentication",
        "Databases",
        "State management",
        "Performance",
        "Security",
        "Deployment",
        "Full-stack system design",
    ],
    "Java Developer": [
        "Core Java",
        "OOP",
        "Collections Framework",
        "Exception handling",
        "JVM and memory",
        "Multithreading",
        "Synchronization",
        "Java 8+ features",
        "Streams and lambdas",
        "Spring Boot",
        "REST APIs",
        "Hibernate",
        "SQL",
        "Microservices",
    ],
    "Data Analyst": [
        "SQL",
        "Joins",
        "Aggregations",
        "Window functions",
        "Excel",
        "Python",
        "Pandas",
        "Data cleaning",
        "Statistics",
        "Probability",
        "Data visualization",
        "Power BI / Tableau concepts",
        "Business metrics",
        "Case studies",
        "Analytical thinking",
    ],
    "Data Scientist": [
        "Statistics",
        "Probability",
        "Hypothesis testing",
        "Python",
        "Pandas and NumPy",
        "Machine learning",
        "Feature engineering",
        "Model evaluation",
        "Experimentation",
        "Deep learning fundamentals",
        "A/B testing",
        "Data storytelling",
        "Business problem solving",
    ],
    "DevOps Engineer": [
        "Linux",
        "Networking",
        "Git",
        "CI/CD",
        "Docker",
        "Kubernetes",
        "Cloud infrastructure",
        "Infrastructure as Code",
        "Terraform",
        "Monitoring",
        "Logging",
        "Deployment strategies",
        "Security",
        "Reliability",
        "Incident management",
    ],
    "Blockchain Developer": [
        "Blockchain fundamentals",
        "Distributed ledgers",
        "Cryptography",
        "Hashing",
        "Consensus algorithms",
        "Ethereum",
        "Solidity",
        "Smart contracts",
        "EVM",
        "Gas optimization",
        "Smart contract security",
        "DeFi concepts",
        "Web3 integration",
        "Wallet authentication",
        "Blockchain architecture",
    ],
}

# ════════════════════════════════════════════════════════════════════════
# COMPANY-STYLE PRESETS (PUBLIC-PATTERN PRACTICE SIMULATIONS ONLY)
# ════════════════════════════════════════════════════════════════════════

COMPANY_STYLE_PROFILES: Dict[str, Dict[str, Any]] = {
    "General Top MNC interview": {
        "style_label": "General Top MNC interview",
        "problem_solving_focus": "Balanced focus on core fundamentals, structured coding/reasoning, applied engineering, and clear trade-off articulation.",
        "communication_focus": "Clear, concise, step-by-step explanations with concrete examples.",
        "structure_guidance": "Progress smoothly from role fundamentals through practical problem-solving, project ownership, and behavioral reasoning.",
        "behavioral_lens": "Collaboration, ownership, conflict resolution, and structured STAR answers.",
    },
    "Google-style interview": {
        "style_label": "Google-style interview",
        "problem_solving_focus": "First-principles reasoning, optimal algorithmic complexity, edge cases, clean abstractions, and ambiguity navigation.",
        "communication_focus": "Think aloud clearly, state assumptions before solving, and justify complexity and scalability trade-offs.",
        "structure_guidance": "Emphasize problem decomposition, multiple solution approaches, Big-O analysis, and open-ended scalability thinking.",
        "behavioral_lens": "Googleyness-inspired collaboration, navigating ambiguity, learning from mistakes, and respectful technical feedback.",
    },
    "Microsoft-style interview": {
        "style_label": "Microsoft-style interview",
        "problem_solving_focus": "Clean code quality, maintainable design, practical debugging, OOP/design patterns, and customer-focused architecture.",
        "communication_focus": "Collaborative, structured dialogue with test-case thinking and incremental refinement.",
        "structure_guidance": "Pair fundamentals and coding/design problems with real-world maintainability, edge-case testing, and growth mindset scenarios.",
        "behavioral_lens": "Growth mindset, inclusive teamwork, mentoring/learning, and customer empathy.",
    },
    "Samsung-style interview": {
        "style_label": "Samsung-style interview",
        "problem_solving_focus": "Strong CS fundamentals, algorithmic efficiency, memory/performance awareness, and careful implementation accuracy.",
        "communication_focus": "Precise technical terminology, dry-run tracing of logic, and clear boundary-condition analysis.",
        "structure_guidance": "Anchor heavily on core CS/role fundamentals, clean problem-solving implementations, complexity bounds, and engineering rigor.",
        "behavioral_lens": "Perseverance, quality focus, structured debugging under constraints, and team accountability.",
    },
    "Amazon-style interview": {
        "style_label": "Amazon-style interview",
        "problem_solving_focus": "Ownership-driven engineering, practical operational excellence, resilient architecture, and measurable customer impact.",
        "communication_focus": "Concise STAR storytelling backed by verifiable outcomes, trade-offs, and ownership clarity ('I' vs 'we').",
        "structure_guidance": "Blend technical depth and operational reliability with leadership-principle-inspired behavioral probes.",
        "behavioral_lens": "Customer obsession, ownership, dive deep, bias for action, and earn trust (without claiming confidential rubrics).",
    },
    "Meta-style interview": {
        "style_label": "Meta-style interview",
        "problem_solving_focus": "High-signal execution speed, clean bug-free coding, high-scale product architecture, and pragmatic trade-offs.",
        "communication_focus": "Crisp, signal-dense answers that quickly get to the core approach, bottlenecks, and metrics.",
        "structure_guidance": "Prioritize tight problem-solving iterations, data-informed decisions, and product-scale reliability.",
        "behavioral_lens": "Moving fast with impact, constructive conflict resolution, proactive ownership, and cross-functional alignment.",
    },
    "Startup interview": {
        "style_label": "Startup interview",
        "problem_solving_focus": "End-to-end shipping velocity, pragmatic MVP-to-scale decisions, debugging production issues, and wearing multiple hats.",
        "communication_focus": "Direct, practical, outcome-oriented explanations balancing speed against technical debt.",
        "structure_guidance": "Focus on real-world build decisions, trade-offs under tight timelines, project ownership, and adaptability.",
        "behavioral_lens": "High agency, comfort with ambiguity, rapid iteration, and resourcefulness.",
    },
    "Custom company": {
        "style_label": "Custom company",
        "problem_solving_focus": "Adapt problem-solving depth to the user's supplied company name and job description.",
        "communication_focus": "Professional, structured, evidence-based answers tailored to the target role.",
        "structure_guidance": "Prioritize competencies explicitly referenced in the job description and role topic map.",
        "behavioral_lens": "Role alignment, teamwork, ownership, and practical problem solving.",
    },
}

COMPANY_STYLE_DISCLAIMER = (
    "Practice simulation inspired by publicly known interview patterns and role expectations. "
    "Questions are AI-generated or template-based and are NOT verified confidential questions from any company."
)

# ════════════════════════════════════════════════════════════════════════
# DIFFICULTY CALIBRATION MATRIX
# ════════════════════════════════════════════════════════════════════════

DIFFICULTY_PROFILES: Dict[str, Dict[str, Any]] = {
    "Easy": {
        "guidance": (
            "Core fundamentals, clear definitions and conceptual explanations, simple coding problems, "
            "basic SQL/programming patterns, introductory ML/CS concepts, and straightforward behavioral questions."
        ),
        "suggested_time_sec": 180,
    },
    "Medium": {
        "guidance": (
            "Practical problem-solving, intermediate DSA, debugging and optimization, real-world engineering scenarios, "
            "applied ML concepts, API/database design, project-based reasoning, and situational STAR behavioral questions."
        ),
        "suggested_time_sec": 300,
    },
    "Hard": {
        "guidance": (
            "Advanced DSA, complex problem-solving, system design and architecture, scalability and performance, "
            "distributed systems, advanced ML/model optimization, trade-off analysis, production failure scenarios, "
            "and challenging project deep dives."
        ),
        "suggested_time_sec": 420,
    },
    "Adaptive": {
        "guidance": (
            "Start at a calibrated baseline appropriate to the candidate's seniority, then scale complexity UP "
            "after strong answers or tighten fundamentals/clarifications after partial or incorrect answers."
        ),
        "suggested_time_sec": 300,
    },
}

# ════════════════════════════════════════════════════════════════════════
# ROLE + ROUND WEIGHTED RUBRIC (9 CATEGORIES)
# ════════════════════════════════════════════════════════════════════════

ALL_EVAL_CATEGORIES = (
    "technical_knowledge",
    "problem_solving",
    "communication",
    "conceptual_clarity",
    "project_understanding",
    "role_relevance",
    "coding_quality",
    "system_design_thinking",
    "behavioral_reasoning",
)

EVAL_CATEGORY_LABELS: Dict[str, str] = {
    "technical_knowledge": "Technical Knowledge",
    "problem_solving": "Problem Solving",
    "communication": "Communication",
    "conceptual_clarity": "Conceptual Clarity",
    "project_understanding": "Project Understanding",
    "role_relevance": "Role Relevance",
    "coding_quality": "Coding Quality",
    "system_design_thinking": "System Design Thinking",
    "behavioral_reasoning": "Behavioral Reasoning",
}

_ENGINEERING_ROLES = {
    "AI Engineer",
    "Machine Learning Engineer",
    "Python Developer",
    "Backend Developer",
    "Software Engineer",
    "Full Stack Developer",
    "Java Developer",
    "DevOps Engineer",
    "Blockchain Developer",
}


def get_applicable_category_weights(role: str, interview_type: str) -> Dict[str, float]:
    """Return normalized weights strictly for categories relevant to the role and round type.

    Categories not applicable to a round (e.g., Coding Quality in HR, System Design in
    Behavioral) receive weight 0 and are omitted so candidates are never unfairly penalized.
    """
    rt = (interview_type or "Mixed MNC Interview").strip()

    if rt == "HR":
        raw = {
            "communication": 0.30,
            "behavioral_reasoning": 0.30,
            "role_relevance": 0.25,
            "conceptual_clarity": 0.15,
        }
    elif rt == "Behavioural":
        raw = {
            "behavioral_reasoning": 0.35,
            "communication": 0.25,
            "problem_solving": 0.15,
            "project_understanding": 0.15,
            "role_relevance": 0.10,
        }
    elif rt == "DSA and Coding":
        raw = {
            "problem_solving": 0.28,
            "coding_quality": 0.24,
            "technical_knowledge": 0.18,
            "conceptual_clarity": 0.12,
            "communication": 0.10,
            "role_relevance": 0.08,
        }
    elif rt == "System Design":
        raw = {
            "system_design_thinking": 0.30,
            "problem_solving": 0.18,
            "technical_knowledge": 0.16,
            "conceptual_clarity": 0.12,
            "communication": 0.12,
            "role_relevance": 0.12,
        }
    elif rt == "Project Deep Dive":
        raw = {
            "project_understanding": 0.32,
            "technical_knowledge": 0.20,
            "problem_solving": 0.14,
            "conceptual_clarity": 0.12,
            "communication": 0.12,
            "role_relevance": 0.10,
        }
    elif rt in ("Machine Learning / AI Technical", "Database and SQL", "Backend and API Development", "Technical Fundamentals"):
        raw = {
            "technical_knowledge": 0.26,
            "conceptual_clarity": 0.20,
            "problem_solving": 0.18,
            "role_relevance": 0.16,
            "communication": 0.10,
            "coding_quality": 0.10 if role in _ENGINEERING_ROLES else 0.0,
        }
    elif rt == "Scenario-Based Problem Solving":
        raw = {
            "problem_solving": 0.28,
            "conceptual_clarity": 0.18,
            "technical_knowledge": 0.16,
            "communication": 0.14,
            "behavioral_reasoning": 0.12,
            "role_relevance": 0.12,
        }
    else:  # Mixed MNC Interview
        raw = {
            "technical_knowledge": 0.22,
            "problem_solving": 0.18,
            "communication": 0.12,
            "conceptual_clarity": 0.14,
            "project_understanding": 0.12,
            "role_relevance": 0.10,
            "coding_quality": 0.06 if role in _ENGINEERING_ROLES else 0.0,
            "system_design_thinking": 0.06 if role in _ENGINEERING_ROLES else 0.0,
            "behavioral_reasoning": 0.06,
        }

    # Drop zero weights and normalize to sum = 1.0
    positive = {k: v for k, v in raw.items() if v > 0}
    total = sum(positive.values()) or 1.0
    return {k: round(v / total, 4) for k, v in positive.items()}


# ════════════════════════════════════════════════════════════════════════
# TOPIC MAP & CUSTOM ROLE DERIVATION
# ════════════════════════════════════════════════════════════════════════

_CUSTOM_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "will", "have", "your",
    "you", "are", "our", "who", "all", "can", "but", "not", "their", "about",
    "team", "work", "role", "experience", "years", "strong", "skills", "good",
    "ability", "knowledge", "using", "build", "building", "develop", "developing",
    "preferred", "required", "plus", "minimum", "degree", "related", "field",
}


def get_role_topics(
    role: str,
    custom_role: Optional[str] = None,
    job_description: Optional[str] = None,
) -> List[str]:
    """Return structured topic list for any supported role or safe Custom role derivation."""
    if role in ROLE_TOPIC_MAPS:
        return list(ROLE_TOPIC_MAPS[role])

    # Custom role: derive strictly from supplied title & JD without inventing skills
    derived: List[str] = []
    seen: Set[str] = set()
    title = (custom_role or role or "").strip()
    if title and title.lower() != "custom":
        derived.append(f"{title} fundamentals")
        seen.add(derived[0].lower())

    if job_description and job_description.strip():
        # Extract explicit technical-looking terms / capitalized phrases / acronyms
        candidates = re.findall(r"\b[A-Z][A-Za-z0-9+#./-]{1,22}\b", job_description)
        for tok in candidates:
            low = tok.lower().strip(".,;:/-")
            if len(low) < 2 or low in _CUSTOM_STOPWORDS or low in seen:
                continue
            seen.add(low)
            derived.append(tok.strip(".,;:/-"))
            if len(derived) >= 12:
                break

    if not derived:
        derived = ["Role fundamentals", "Problem solving", "Communication", "Practical scenarios"]
    return derived


def get_company_style_profile(company_style: str, custom_company: Optional[str] = None) -> Dict[str, Any]:
    base = COMPANY_STYLE_PROFILES.get(company_style) or COMPANY_STYLE_PROFILES["General Top MNC interview"]
    profile = dict(base)
    if company_style == "Custom company" and custom_company and custom_company.strip():
        profile["style_label"] = f"{custom_company.strip()[:60]}-style interview"
    profile["disclaimer"] = COMPANY_STYLE_DISCLAIMER
    return profile


def get_difficulty_profile(difficulty: str) -> Dict[str, Any]:
    return dict(DIFFICULTY_PROFILES.get(difficulty) or DIFFICULTY_PROFILES["Medium"])


def is_fresher_level(seniority: str) -> bool:
    s = (seniority or "").lower()
    return any(tok in s for tok in ("fresher", "graduate", "intern", "entry"))


def build_round_blueprint(
    role: str,
    seniority: str,
    interview_type: str,
    target_questions: int,
    has_projects: bool = False,
) -> List[str]:
    """Build a realistic sequence of rounds tailored to role, seniority, duration & round type.

    Explicitly avoids forcing System Design into Fresher/Graduate Mixed interviews.
    """
    n = max(1, int(target_questions))
    rt = (interview_type or "Mixed MNC Interview").strip()

    if rt != "Mixed MNC Interview":
        return [rt] * n

    fresher = is_fresher_level(seniority)
    is_ml_ai = role in ("AI Engineer", "Machine Learning Engineer", "Data Scientist")
    is_data = role == "Data Analyst"

    if is_ml_ai:
        core_seq = [
            "Technical Fundamentals",
            "Machine Learning / AI Technical",
            "DSA and Coding",
            "Project Deep Dive" if has_projects else "Scenario-Based Problem Solving",
            "Behavioural",
            "Machine Learning / AI Technical" if fresher else "System Design",
            "Technical Fundamentals",
            "HR",
            "Scenario-Based Problem Solving",
            "Project Deep Dive" if has_projects else "HR",
        ]
    elif is_data:
        core_seq = [
            "Technical Fundamentals",
            "Database and SQL",
            "Scenario-Based Problem Solving",
            "Project Deep Dive" if has_projects else "Database and SQL",
            "Behavioural",
            "Technical Fundamentals",
            "HR",
            "Scenario-Based Problem Solving",
            "Database and SQL",
            "HR",
        ]
    elif role in ("Backend Developer", "Python Developer", "Java Developer", "Full Stack Developer"):
        core_seq = [
            "Technical Fundamentals",
            "Backend and API Development",
            "DSA and Coding",
            "Database and SQL",
            "Project Deep Dive" if has_projects else "Scenario-Based Problem Solving",
            "Technical Fundamentals" if fresher else "System Design",
            "Behavioural",
            "DSA and Coding",
            "HR",
            "Scenario-Based Problem Solving",
        ]
    elif role in ("DevOps Engineer", "Blockchain Developer"):
        core_seq = [
            "Technical Fundamentals",
            "Scenario-Based Problem Solving",
            "Technical Fundamentals",
            "Project Deep Dive" if has_projects else "Scenario-Based Problem Solving",
            "Behavioural",
            "Technical Fundamentals" if fresher else "System Design",
            "Scenario-Based Problem Solving",
            "HR",
            "Technical Fundamentals",
            "HR",
        ]
    else:  # Software Engineer / Custom
        core_seq = [
            "Technical Fundamentals",
            "DSA and Coding",
            "Project Deep Dive" if has_projects else "Database and SQL",
            "Scenario-Based Problem Solving",
            "Behavioural",
            "DSA and Coding" if fresher else "System Design",
            "Technical Fundamentals",
            "HR",
            "Scenario-Based Problem Solving",
            "DSA and Coding",
        ]

    # Ensure every Mixed interview of length >= 4 stays balanced & respects seniority
    return [core_seq[i % len(core_seq)] for i in range(n)]


# ════════════════════════════════════════════════════════════════════════
# DETERMINISTIC VALIDATION & DUPLICATE DETECTION
# ════════════════════════════════════════════════════════════════════════

_NORM_RE = re.compile(r"[^a-z0-9\s]")


def normalize_question_text(text: str) -> str:
    return re.sub(r"\s+", " ", _NORM_RE.sub(" ", (text or "").lower())).strip()


def _token_set(text: str) -> Set[str]:
    stop = {"the", "a", "an", "is", "are", "of", "in", "to", "for", "and", "or", "how", "what", "why", "would", "you", "your", "can", "explain", "describe"}
    return {t for t in normalize_question_text(text).split() if len(t) > 2 and t not in stop}


def is_duplicate_question(candidate: str, existing_questions: List[str], threshold: float = 0.72) -> bool:
    """Detect exact or near-duplicate questions using normalized equality + Jaccard overlap."""
    norm_cand = normalize_question_text(candidate)
    if not norm_cand:
        return True
    cand_tokens = _token_set(candidate)

    for prev in existing_questions:
        norm_prev = normalize_question_text(prev)
        if not norm_prev:
            continue
        if norm_cand == norm_prev:
            return True
        prev_tokens = _token_set(prev)
        if cand_tokens and prev_tokens:
            inter = len(cand_tokens & prev_tokens)
            union = len(cand_tokens | prev_tokens)
            if union > 0 and (inter / union) >= threshold:
                return True
    return False


def make_question_id(role: str, topic: str, question_text: str, idx: int = 0) -> str:
    raw = f"{role}|{topic}|{normalize_question_text(question_text)[:80]}|{idx}"
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
    role_slug = re.sub(r"[^a-z0-9]+", "", (role or "gen").lower())[:6]
    return f"q_{role_slug}_{digest}"


def deduplicate_questions(items: List[Dict[str, Any]], seen_external: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Keep only unique, non-empty questions."""
    kept: List[Dict[str, Any]] = []
    seen_texts: List[str] = list(seen_external or [])
    for q in items:
        q_text = (q.get("question") or "").strip()
        if len(q_text) < 10:
            continue
        if is_duplicate_question(q_text, seen_texts):
            continue
        seen_texts.append(q_text)
        kept.append(q)
    return kept


# ════════════════════════════════════════════════════════════════════════
# CURATED ROLE-SPECIFIC FALLBACK TEMPLATES (USED ONLY IF AI PROVIDERS FAIL)
# ════════════════════════════════════════════════════════════════════════

_FALLBACK_BANK: Dict[str, List[Tuple[str, str, str, str, List[str], str]]] = {
    # (topic, round_type, difficulty, question, key_concepts, sample_answer)
    "AI Engineer": [
        ("RAG architecture", "Machine Learning / AI Technical", "Medium",
         "Walk through how you would design a Retrieval-Augmented Generation (RAG) pipeline to reduce hallucinations in a domain Q&A assistant.",
         ["Chunking strategy", "Embeddings", "Vector search", "Reranking", "Citation grounding", "Evaluation"],
         "Split documents with semantic overlap, generate embeddings into a vector index, retrieve top-k candidates with hybrid keyword+vector search, rerank for relevance, constrain the prompt to answer strictly from retrieved chunks with citations, and evaluate faithfulness and recall."),
        ("Transformers and attention", "Technical Fundamentals", "Hard",
         "Explain scaled dot-product self-attention in Transformers and why the scaling factor sqrt(d_k) is important.",
         ["Query/Key/Value projections", "Softmax saturation", "Gradient stability", "O(n^2) complexity"],
         "Self-attention projects inputs into Q, K, and V, computes dot-product similarities QK^T, divides by sqrt(d_k) to prevent large dot products from pushing softmax into tiny-gradient saturation regions, applies softmax weights, and aggregates V."),
        ("AI agents and tool calling", "System Design", "Medium",
         "How do you safely validate and handle errors when an LLM agent executes external tool calls in production?",
         ["JSON schema validation", "Allowlists", "Timeouts & retries", "Prompt-injection defense", "Audit logging"],
         "Define strict Pydantic/JSON schemas for tool arguments, allowlist permitted actions, isolate untrusted data from instructions, enforce server-side authorization and timeouts, and return structured error feedback for safe recovery."),
        ("Model evaluation", "Technical Fundamentals", "Easy",
         "What is the difference between fine-tuning an LLM and using prompt engineering with RAG?",
         ["Knowledge freshness", "Cost & latency", "Behavior vs facts", "Evaluation metrics"],
         "Prompt engineering and RAG supply up-to-date external facts at inference time with lower cost and traceable citations. Fine-tuning adapts the model's style, format, or specialized reasoning patterns on curated training data."),
    ],
    "Machine Learning Engineer": [
        ("Bias and variance", "Technical Fundamentals", "Easy",
         "Explain the bias-variance trade-off and how it relates to underfitting and overfitting.",
         ["Bias", "Variance", "Regularization", "Cross-validation"],
         "High bias causes underfitting (model is too simple); high variance causes overfitting (model memorizes training noise). Balancing complexity, regularization, data size, and cross-validation minimizes generalization error."),
        ("Random Forest", "Machine Learning / AI Technical", "Medium",
         "Compare Random Forest bagging with gradient boosting (such as XGBoost) in terms of bias, variance, and overfitting risk.",
         ["Bagging vs boosting", "Parallel vs sequential", "Variance vs bias reduction", "Hyperparameters"],
         "Random Forest trains independent trees in parallel on bootstrapped samples and random feature subsets to reduce variance. Gradient boosting trains shallow trees sequentially on residuals to reduce bias, requiring careful learning-rate and regularization tuning."),
        ("Monitoring and drift", "System Design", "Hard",
         "A production classifier's accuracy drops three months after launch. How would you diagnose data drift, concept drift, and pipeline issues?",
         ["Feature distribution shift", "PSI/KS test", "Label delay", "Rollback & retraining"],
         "Check upstream schema/pipeline bugs first, inspect prediction and input feature distributions against training baselines (e.g., PSI/KS), collect delayed ground-truth labels to distinguish covariate shift from concept drift, and trigger validated retraining."),
        ("Cross-validation", "Technical Fundamentals", "Medium",
         "Why should feature scaling and target encoding happen inside each cross-validation fold rather than on the full dataset?",
         ["Data leakage", "Optimistic CV scores", "Pipeline encapsulation"],
         "Fitting preprocessors on the full dataset leaks validation-set statistics into training, producing overly optimistic CV metrics. Wrapping preprocessing and the estimator in a Pipeline keeps each fold isolated."),
    ],
    "Python Developer": [
        ("Decorators", "Technical Fundamentals", "Easy",
         "What is a Python decorator, and why should you use functools.wraps when writing one?",
         ["Higher-order functions", "Closures", "Metadata preservation"],
         "A decorator wraps a function to add cross-cutting behavior like logging or caching without modifying its body. functools.wraps preserves the wrapped function's __name__, __doc__, and signature metadata."),
        ("Generators", "DSA and Coding", "Medium",
         "How do Python generators differ from lists, and when would you choose a generator in a data-processing service?",
         ["Lazy evaluation", "yield keyword", "O(1) memory footprint", "Single-pass iteration"],
         "Lists materialize every item in memory upfront, whereas generators yield items lazily on demand in constant extra memory—ideal for streaming large files or logs."),
        ("Async programming", "Backend and API Development", "Hard",
         "Explain when to choose asyncio, multithreading, or multiprocessing in Python given the GIL.",
         ["GIL", "I/O-bound vs CPU-bound", "Event loop", "Process isolation"],
         "Use asyncio or threads for I/O-bound workloads where waiting releases the GIL or yields to the event loop; use multiprocessing for CPU-bound work requiring true multi-core parallelism."),
        ("Testing", "Technical Fundamentals", "Medium",
         "How do you structure reliable unit tests in pytest for a Flask API that calls an external service?",
         ["Fixtures", "Mocking", "Test client", "Edge cases"],
         "Use pytest fixtures for app/test_client setup, mock external HTTP/AI calls so tests remain deterministic and fast, and assert status codes, schema payloads, and error paths."),
    ],
    "Backend Developer": [
        ("Database indexing", "Database and SQL", "Medium",
         "How do B-tree database indexes speed up reads, and what write/storage trade-offs do they introduce?",
         ["B-tree structure", "Selectivity", "Composite index leftmost prefix", "Write amplification"],
         "B-tree indexes keep sorted pointers so lookups run in O(log n) instead of full table scans. Each index adds disk overhead and must be updated on INSERT/UPDATE/DELETE, increasing write latency."),
        ("Caching", "System Design", "Hard",
         "Design a caching layer with Redis for a read-heavy API. How would you prevent cache stampedes and stale data?",
         ["Cache-aside", "TTL + jitter", "Mutex/singleflight", "Invalidation strategy"],
         "Use cache-aside reads with TTLs plus random jitter to avoid synchronized expiry, protect hot keys with request coalescing or locks to stop stampedes, and explicitly invalidate keys on mutations."),
        ("Authentication and authorization", "Backend and API Development", "Easy",
         "What is the difference between authentication and authorization, and how do JWTs fit into REST API security?",
         ["Identity vs permissions", "Signed claims", "Expiry & refresh", "RBAC"],
         "Authentication verifies who a caller is; authorization verifies what they may access. JWTs carry signed identity/role claims with short expiry, though server-side revocation lists or session checks remain vital for sensitive actions."),
        ("Transactions", "Database and SQL", "Medium",
         "Explain ACID properties in relational databases with an example of a failure mode when isolation is misconfigured.",
         ["Atomicity", "Consistency", "Isolation", "Durability", "Race conditions"],
         "ACID guarantees all-or-nothing commits, invariant preservation, controlled concurrent visibility, and persistent writes. Weak isolation can allow lost updates or dirty reads during concurrent balance deductions."),
    ],
    "Software Engineer": [
        ("DSA", "DSA and Coding", "Medium",
         "Explain how a hash map achieves O(1) average lookup and what happens when collisions accumulate.",
         ["Hashing", "Chaining vs open addressing", "Load factor", "Resizing"],
         "A hash function maps keys to bucket indices for O(1) average access. Collisions are resolved by chaining or probing; when the load factor crosses a threshold, the table resizes and rehashes to keep operations fast."),
        ("Complexity analysis", "Technical Fundamentals", "Easy",
         "What is the difference between time complexity and space complexity? Give an example where trading space improves time.",
         ["Big-O", "Auxiliary space", "Memoization / hash lookup"],
         "Time complexity measures operations as input grows; space complexity measures memory usage. Storing seen numbers in a hash set turns Two Sum from O(n^2) time / O(1) space into O(n) time / O(n) space."),
        ("Operating systems", "Technical Fundamentals", "Medium",
         "Compare processes and threads in terms of memory isolation, context switching cost, and fault containment.",
         ["Address space", "Shared heap", "IPC", "Crash isolation"],
         "Processes own isolated address spaces (safer fault containment, heavier context switch, IPC needed). Threads share process memory (lighter switching and easy sharing, but require synchronization to avoid race conditions)."),
        ("System design", "System Design", "Hard",
         "Design a URL shortener supporting high read traffic, custom aliases, and analytics.",
         ["Key generation", "Base62 encoding", "DB partitioning", "Caching", "Redirect codes"],
         "Generate unique short keys via counter/hash with collision checks and Base62 encoding, cache hot mappings in Redis, serve 301/302 redirects behind load balancers, and log click events asynchronously via a queue."),
    ],
    "Full Stack Developer": [
        ("JavaScript", "Technical Fundamentals", "Easy",
         "Explain the JavaScript event loop, microtasks (Promises), and macrotasks (setTimeout).",
         ["Call stack", "Microtask queue", "Task queue", "Non-blocking I/O"],
         "Synchronous code runs on the call stack; when empty, the event loop drains all microtasks (Promise callbacks) before executing the next macrotask like setTimeout."),
        ("Security", "Backend and API Development", "Medium",
         "Explain XSS and CSRF vulnerabilities in web apps and the standard defenses for each.",
         ["Output escaping", "CSP", "SameSite cookies", "CSRF tokens"],
         "XSS injects executable scripts into pages—prevent via proper escaping, avoiding unsafe innerHTML, and strict CSP headers. CSRF tricks browsers into sending authenticated requests—prevent with SameSite cookies and CSRF tokens."),
        ("Performance", "Frontend architecture", "Medium",
         "How would you diagnose and optimize a slow-loading dashboard page that fetches multiple API endpoints?",
         ["Waterfalls", "Parallel fetch", "Pagination", "Caching", "Payload reduction"],
         "Inspect network waterfalls in DevTools, parallelize independent API calls with Promise.all, paginate large tables, compress responses, cache static assets, and trim unnecessary DOM re-renders."),
        ("Full-stack system design", "System Design", "Hard",
         "How would you design real-time notifications across a web client and REST backend?",
         ["SSE vs WebSockets", "Reconnection", "Persistence", "Read/unread state"],
         "Store notifications durably in a database with read flags, push live updates via Server-Sent Events or WebSockets with exponential-backoff reconnection, and sync missed items on reconnect."),
    ],
    "Java Developer": [
        ("Collections Framework", "Technical Fundamentals", "Medium",
         "How does HashMap work internally in Java 8+, including what changed when a bucket has many collisions?",
         ["hashCode/equals", "Bucket array", "Linked list to Red-Black Tree", "Load factor 0.75"],
         "HashMap hashes keys into buckets and handles collisions with linked lists; in Java 8+, once a bucket exceeds 8 nodes (and table capacity >= 64), it converts to a balanced Red-Black Tree, lowering worst-case lookup from O(n) to O(log n)."),
        ("JVM and memory", "Technical Fundamentals", "Easy",
         "Distinguish between Stack memory and Heap memory in the JVM.",
         ["Method frames", "Object allocation", "Garbage collection", "StackOverflowError vs OutOfMemoryError"],
         "Each thread gets a Stack for local primitives, references, and call frames; the shared Heap holds object instances managed by the garbage collector."),
        ("Multithreading", "Technical Fundamentals", "Hard",
         "Compare synchronized, ReentrantLock, and volatile in Java concurrency.",
         ["Atomicity", "Visibility", "Fairness & tryLock", "Memory barrier"],
         "volatile guarantees cross-thread visibility without compound atomicity. synchronized provides mutual exclusion and visibility automatically; ReentrantLock adds tryLock, timeouts, interruptibility, and optional fairness."),
        ("Spring Boot", "Backend and API Development", "Medium",
         "How does dependency injection work in Spring Boot, and why is constructor injection preferred over field injection?",
         ["IoC container", "Immutability", "Testability", "Circular dependency detection"],
         "Spring's IoC container manages bean lifecycles and injects dependencies. Constructor injection enforces required dependencies, enables final fields, simplifies unit testing without Spring context, and detects circular dependencies early."),
    ],
    "Data Analyst": [
        ("Window functions", "Database and SQL", "Medium",
         "Compare ROW_NUMBER(), RANK(), and DENSE_RANK() in SQL with a concrete ranking example.",
         ["Tie handling", "PARTITION BY", "ORDER BY", "Top-N per group"],
         "For tied values (100, 100, 90): ROW_NUMBER assigns 1,2,3; RANK assigns 1,1,3 (skips rank 2); DENSE_RANK assigns 1,1,2 (no gaps). Useful for top-N-per-department reports."),
        ("Joins", "Database and SQL", "Easy",
         "Explain the difference between INNER JOIN, LEFT JOIN, and finding unmatched rows using SQL.",
         ["Null preservation", "Row multiplication risk", "Anti-join pattern"],
         "INNER JOIN returns only matching keys; LEFT JOIN preserves all left rows with NULLs for non-matches. Filtering WHERE right.id IS NULL finds rows missing in the right table."),
        ("Data cleaning", "Technical Fundamentals", "Medium",
         "You receive a sales dataset with duplicates, missing regions, and outlier totals. How do you clean it before reporting?",
         ["Profiling", "Deduplication keys", "Missing-value policy", "Outlier investigation", "Auditability"],
         "Profile distributions first, define business deduplication keys, investigate whether outliers are real enterprise orders or entry errors, handle missing values transparently, and document every transformation step."),
        ("Business metrics", "Scenario-Based Problem Solving", "Medium",
         "Monthly active users are flat, but weekly revenue dropped 15%. Walk through how you would investigate the root cause.",
         ["Metric decomposition", "Segmentation", "Funnel analysis", "Hypothesis checking"],
         "Decompose revenue into users * conversion * average order value, segment by region/channel/plan/cohort, check tracking outages or pricing changes, and quantify each driver's contribution."),
    ],
    "Data Scientist": [
        ("Hypothesis testing", "Technical Fundamentals", "Easy",
         "Explain what a p-value really means and describe Type I vs Type II errors.",
         ["Null hypothesis", "False positive (alpha)", "False negative (beta)", "Statistical power"],
         "A p-value is the probability of observing data at least as extreme as yours assuming the null hypothesis is true—not the probability that the null is true. Type I rejects a true null; Type II fails to reject a false null."),
        ("A/B testing", "Scenario-Based Problem Solving", "Medium",
         "How would you design and validate an A/B test for a new recommendation ranking algorithm?",
         ["Randomization unit", "Sample size & power", "Guardrail metrics", "Novelty & peeking"],
         "Choose an independent randomization unit, define primary and guardrail metrics, calculate sample size beforehand, verify Sample Ratio Mismatch, avoid early stopping/peeking, and assess practical vs statistical significance."),
        ("Feature engineering", "Machine Learning / AI Technical", "Medium",
         "How do you handle severe class imbalance (e.g., 2% positive class) in a fraud or churn model?",
         ["Precision-Recall / F1 / PR-AUC", "Class weights", "Threshold tuning", "Leak-free resampling"],
         "Avoid raw accuracy; evaluate PR-AUC/F1/cost matrix, use class weights or leak-free resampling inside training folds only, and tune decision thresholds to business precision/recall trade-offs."),
        ("Experimentation", "Scenario-Based Problem Solving", "Hard",
         "Your offline AUC improved by 0.04, yet online conversion dropped after deployment. What could explain this gap?",
         ["Offline-online skew", "Proxy metric mismatch", "Latency impact", "Feedback loops"],
         "Check training-serving skew, data leakage in offline splits, mismatch between ranking AUC and user conversion, added inference latency, or cold-start degradation."),
    ],
    "DevOps Engineer": [
        ("Docker", "Technical Fundamentals", "Easy",
         "What is the difference between a Docker image and a container, and how do multi-stage builds reduce image size?",
         ["Read-only layers", "Runtime instance", "Build vs runtime stage", "Attack surface"],
         "An image is an immutable layered filesystem template; a container is a running instance. Multi-stage builds compile dependencies in a build stage and copy only runtime artifacts to a minimal final image."),
        ("Kubernetes", "Technical Fundamentals", "Medium",
         "Explain Kubernetes liveness, readiness, and startup probes and the outage caused when they are misconfigured.",
         ["Traffic gating", "Restart loops", "Dependency coupling"],
         "Readiness gates Service traffic, liveness restarts stuck containers, and startup protects slow-booting apps. Pointing liveness at a flaky external DB can trigger cascading restart storms."),
        ("Deployment strategies", "System Design", "Medium",
         "Compare rolling updates, blue-green deployments, and canary releases with rollback considerations.",
         ["Blast radius", "Traffic shifting", "DB schema compatibility", "Automated rollback"],
         "Rolling updates gradually replace pods; blue-green swaps traffic between full environments for fast rollback; canary shifts a small traffic fraction first to monitor errors and latency before full rollout."),
        ("Incident management", "Scenario-Based Problem Solving", "Hard",
         "A production API suddenly spikes to 50% HTTP 5xx errors after a deployment. Walk through your incident response.",
         ["Triage & blast radius", "Rollback first", "Metrics/logs/traces", "Blameless postmortem"],
         "Stabilize user impact first (rollback or disable feature flag), inspect recent diffs, logs, metrics, and dependency health to isolate root cause, communicate clearly, and run a blameless postmortem with concrete prevention actions."),
    ],
    "Blockchain Developer": [
        ("Consensus algorithms", "Technical Fundamentals", "Easy",
         "Compare Proof of Work (PoW) and Proof of Stake (PoS) in terms of security model, energy usage, and finality.",
         ["Hash power vs economic stake", "Slashing", "Energy efficiency", "51% attack cost"],
         "PoW secures consensus via computational work and energy expenditure; PoS secures consensus via staked capital subject to slashing penalties, dramatically reducing energy use and enabling explicit finality mechanisms."),
        ("Smart contract security", "Technical Fundamentals", "Hard",
         "Explain a reentrancy attack in Solidity and the patterns used to prevent it.",
         ["External call ordering", "Checks-Effects-Interactions", "ReentrancyGuard", "Pull payments"],
         "A reentrancy attack occurs when an external call lets a malicious contract re-enter before state balances are updated. Follow Checks-Effects-Interactions, update state before external calls, and apply OpenZeppelin's ReentrancyGuard."),
        ("Gas optimization", "DSA and Coding", "Medium",
         "Name practical techniques for reducing gas consumption in Ethereum Solidity smart contracts.",
         ["Storage packing", "calldata vs memory", "Events vs storage", "Unchecked loops"],
         "Pack smaller struct fields into 32-byte slots, minimize SSTORE writes, use calldata for read-only external arrays, emit events for historical logs, and avoid unbounded loops over dynamic arrays."),
        ("Wallet authentication", "Backend and API Development", "Medium",
         "How do you implement secure wallet-based authentication (Sign-In with Ethereum) without storing private keys?",
         ["Nonce challenge", "EIP-4361 / ECDSA signature", "ecrecover", "Replay protection"],
         "Issue a unique short-lived server nonce, ask the user's wallet to sign a domain-bound SIWE message, verify the recovered signer address server-side, invalidate the nonce to prevent replay attacks, and issue a scoped session token."),
    ],
}


def build_fallback_prep_questions(
    role: str,
    company_style: str,
    difficulty: str,
    interview_type: str,
    target_count: int,
    custom_role: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministic role-specific fallback preparation pack when AI providers are unavailable."""
    topics = get_role_topics(role, custom_role=custom_role)
    bank = _FALLBACK_BANK.get(role) or _FALLBACK_BANK["Software Engineer"]
    company_prof = get_company_style_profile(company_style)
    diff_val = "Medium" if difficulty == "Adaptive" else difficulty
    time_limit = get_difficulty_profile(difficulty)["suggested_time_sec"]

    questions: List[Dict[str, Any]] = []
    for i in range(min(target_count, max(len(bank), 4))):
        if i < len(bank):
            topic, round_name, q_diff, q_text, concepts, sample = bank[i]
        else:
            topic = topics[i % len(topics)]
            round_name = interview_type if interview_type != "Mixed MNC Interview" else "Technical Fundamentals"
            q_diff = diff_val
            q_text = f"In the context of a {custom_role or role} role, explain how you apply {topic} to solve a real-world engineering problem."
            concepts = [topic, "Trade-off analysis", "Testing & reliability", "Production impact"]
            sample = f"Define the core mechanics of {topic}, present a concrete problem where it applies, explain trade-offs against alternatives, and describe how you verify correctness."

        questions.append({
            "question_id": make_question_id(role, topic, q_text, i),
            "role": custom_role if role == "Custom" and custom_role else role,
            "company_style": company_prof["style_label"],
            "category": round_name,
            "interview_round": round_name,
            "difficulty": q_diff,
            "topic": topic,
            "question": q_text,
            "question_intent": f"Evaluate practical {topic} depth aligned with {company_prof['style_label']} expectations.",
            "why_asked": f"Tests core {topic} reasoning required for {custom_role or role} positions.",
            "key_concepts": concepts,
            "expected_concepts": concepts,
            "evaluation_criteria": ["Technical accuracy", "Logical structure", "Concrete reasoning"],
            "suggested_time_limit_sec": time_limit,
            "follow_up_strategy": f"Probe trade-offs, edge cases, and failure modes related to {topic}.",
            "sample_answer": sample,
            "detailed_explanation": sample,
            "practical_example": f"Relate {topic} to a measurable bottleneck or reliability requirement in production.",
            "common_mistakes": ["Giving only a textbook definition without explaining trade-offs or edge cases."],
            "follow_up_questions": [f"What edge cases or failure modes arise with {topic} at scale?"],
            "coding_details": None,
            "system_design_details": None,
            "behavioral_framework": None,
        })

    return {
        "questions": questions,
        "project_questions": [],
        "preparation_tips": [
            company_prof["communication_focus"],
            "Fallback template guide shown because AI providers were temporarily unavailable.",
        ],
        "is_fallback": True,
    }


def get_fallback_live_question(
    role: str,
    asked_questions: List[str],
    difficulty: str = "Medium",
    interview_type: str = "Technical Fundamentals",
    custom_role: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Return a non-duplicate fallback live question (question_text, topic, category)."""
    bank = _FALLBACK_BANK.get(role) or _FALLBACK_BANK["Software Engineer"]
    for topic, r_type, _diff, q_text, _concepts, _sample in bank:
        if not is_duplicate_question(q_text, asked_questions):
            return q_text, topic, r_type

    topics = get_role_topics(role, custom_role=custom_role)
    for topic in topics:
        q_text = f"Walk through a practical challenge involving {topic} in a {custom_role or role} role. What trade-offs would you consider?"
        if not is_duplicate_question(q_text, asked_questions):
            return q_text, topic, interview_type

    fallback_q = f"Describe a complex problem you solved recently related to {custom_role or role}, including your approach, alternatives considered, and result."
    return fallback_q, "Problem Solving", "Behavioural"
