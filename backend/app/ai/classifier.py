"""Automatic document classification, sensitivity detection, and tag extraction.

Uses a lightweight Scikit-Learn TF-IDF + LogisticRegression pipeline trained at
startup on representative enterprise samples across 5 categories:
    Finance, HR, Legal, Engineering, Policy

Why this design?
- Zero external API cost and instant (<5ms) inference.
- Easy to inspect and explain in technical interviews.
"""

import re
from functools import lru_cache
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

# Curated seed examples for each enterprise document category
TRAINING_SAMPLES: list[tuple[str, str]] = [
    # Finance
    ("quarterly revenue balance sheet profit loss EBITDA cash flow audit forecast", "Finance"),
    ("annual budget allocation invoice accounts payable receivable tax filing ledger", "Finance"),
    ("Q4 earnings report operating margin gross profit investor financial statements", "Finance"),
    ("payroll expense report reimbursement travel budget cost center treasury", "Finance"),
    # HR
    ("employee onboarding handbook benefits health insurance paid time off PTO leave", "HR"),
    ("performance review cycle promotion criteria compensation bands salary matrix", "HR"),
    ("recruitment interview rubric offer letter hiring pipeline talent acquisition", "HR"),
    ("code of conduct workplace harassment training parental leave wellness program", "HR"),
    # Legal
    ("non disclosure agreement NDA confidentiality clause indemnification liability", "Legal"),
    ("master services agreement MSA contract renewal termination governing law", "Legal"),
    ("intellectual property patent licensing copyright trademark dispute settlement", "Legal"),
    ("vendor compliance SLA breach penalty arbitration legal counsel memorandum", "Legal"),
    # Engineering
    ("system architecture microservices kubernetes deployment docker CI CD pipeline", "Engineering"),
    ("REST API endpoint authentication latency database schema migration PostgreSQL", "Engineering"),
    ("incident postmortem root cause analysis outage SRE monitoring alert runbook", "Engineering"),
    ("machine learning model training vector database embeddings inference benchmark", "Engineering"),
    # Policy
    ("information security policy access control RBAC password MFA encryption standard", "Policy"),
    ("data retention GDPR SOC2 ISO27001 privacy governance compliance framework", "Policy"),
    ("remote work policy acceptable use device management VPN BYOD guidelines", "Policy"),
    ("change management approval workflow audit trail vendor risk assessment policy", "Policy"),
]

# Keyword heuristics for assigning sensitivity tiers
CONFIDENTIAL_KEYWORDS = {
    "confidential", "restricted", "secret", "nda", "salary", "compensation",
    "ebitda", "acquisition", "merger", "ssn", "password", "private key",
    "proprietary", "board only", "attorney-client", "privileged", "executive only",
}

INTERNAL_KEYWORDS = {
    "internal", "employee", "onboarding", "runbook", "architecture", "schema",
    "sprint", "roadmap", "budget", "vendor", "compliance", "audit", "quarterly",
    "incident", "postmortem", "migration", "handbook",
}


@lru_cache(maxsize=1)
def get_classifier_pipeline() -> Pipeline:
    """Train and cache the TF-IDF + LogisticRegression classifier pipeline."""
    texts = [text for text, _ in TRAINING_SAMPLES]
    labels = [label for _, label in TRAINING_SAMPLES]

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(stop_words="english", ngram_range=(1, 2))),
        ("clf", LogisticRegression(max_iter=1000, random_state=42)),
    ])
    pipeline.fit(texts, labels)
    return pipeline


def classify_category(text: str) -> str:
    """Predict the enterprise category of a document."""
    if not text or not text.strip():
        return "Policy"
    pipeline = get_classifier_pipeline()
    return str(pipeline.predict([text[:4000]])[0])


def detect_sensitivity(text: str) -> str:
    """Determine sensitivity level: Public, Internal, or Confidential."""
    lowered = text.lower()
    if any(keyword in lowered for keyword in CONFIDENTIAL_KEYWORDS):
        return "Confidential"
    if any(keyword in lowered for keyword in INTERNAL_KEYWORDS):
        return "Internal"
    return "Public"


def extract_tags(text: str, max_tags: int = 5) -> list[str]:
    """Extract top keyword tags using TF-IDF term frequency weighting."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) < 20:
        return ["general"]

    vec = TfidfVectorizer(stop_words="english", max_features=40)
    try:
        matrix = vec.fit_transform([cleaned[:6000]])
    except ValueError:
        return ["general"]

    scores = matrix.toarray()[0]
    terms = vec.get_feature_names_out()
    ranked = sorted(zip(terms, scores), key=lambda pair: pair[1], reverse=True)
    return [term for term, score in ranked[:max_tags] if score > 0 and len(term) > 2]


def extractive_summary(text: str, max_sentences: int = 2) -> str:
    """Build a crisp summary from the opening meaningful sentences."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return "No readable text extracted."
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    chosen = [s.strip() for s in sentences if len(s.strip()) > 25][:max_sentences]
    if not chosen:
        return cleaned[:240]
    summary = " ".join(chosen)
    return summary[:320] + ("..." if len(summary) > 320 else "")


def analyze_document(text: str, override_sensitivity: str | None = None) -> dict:
    """Run full metadata extraction on uploaded document text."""
    category = classify_category(text)
    sensitivity = override_sensitivity or detect_sensitivity(text)
    tags = extract_tags(text)
    summary = extractive_summary(text)
    return {
        "category": category,
        "sensitivity": sensitivity,
        "tags": tags,
        "summary": summary,
    }
