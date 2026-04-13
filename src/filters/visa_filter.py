import logging
import re

logger = logging.getLogger(__name__)

# Keywords that indicate NO visa sponsorship (auto-reject)
NEGATIVE_KEYWORDS = [
    r"must be (?:a )?u\.?s\.? citizen",
    r"must be (?:a )?united states citizen",
    r"u\.?s\.? citizen(?:ship)? (?:is )?required",
    r"permanent resident required",
    r"no visa sponsorship",
    r"will not sponsor",
    r"unable to sponsor",
    r"cannot sponsor",
    r"not able to sponsor",
    r"does not sponsor",
    r"without visa sponsorship",
    r"not eligible for visa sponsorship",
    r"must have (?:a )?(?:valid )?green card",
    r"security clearance required",
    r"active security clearance",
    r"must be eligible for.*security clearance",
    r"us persons? only",
    r"itar restricted",
]

# Keywords that indicate YES visa sponsorship (positive signal)
POSITIVE_KEYWORDS = [
    r"visa sponsorship (?:is )?available",
    r"will(?:ing to)? sponsor",
    r"h[- ]?1b sponsorship",
    r"open to (?:visa )?sponsorship",
    r"sponsor(?:s|ing) visa",
    r"immigration support",
    r"international candidates? welcome",
    r"relocation and visa support",
]


def visa_keyword_score(description: str) -> float:
    """Quick keyword-based visa sponsorship scoring. Returns 0.0-1.0."""
    if not description:
        return 0.5  # Unknown — needs AI review

    text = description.lower()

    # Check negative signals first
    for pattern in NEGATIVE_KEYWORDS:
        if re.search(pattern, text):
            return 0.0

    # Check positive signals
    for pattern in POSITIVE_KEYWORDS:
        if re.search(pattern, text):
            return 1.0

    # No clear signal — ambiguous
    return 0.5


def visa_ai_score(description: str, llm_client) -> float:
    """Use AI to assess visa sponsorship likelihood for ambiguous postings."""
    prompt = f"""Analyze this job posting and determine if the company is likely to sponsor work visas (H1B) for this role.

Job description:
{description[:3000]}

Answer with exactly one of:
- YES (score 1.0) — the posting explicitly mentions or strongly implies visa sponsorship
- LIKELY (score 0.7) — it's a large tech company that typically sponsors, no restrictions mentioned
- UNCLEAR (score 0.5) — not enough information to determine
- UNLIKELY (score 0.3) — small company or signs suggest no sponsorship
- NO (score 0.0) — explicitly states no sponsorship or requires citizenship

Reply in this exact format:
VERDICT: <YES/LIKELY/UNCLEAR/UNLIKELY/NO>
REASON: <one sentence explanation>"""

    try:
        response = llm_client.ask(prompt)
        # Parse verdict from response
        verdict_map = {
            "YES": 1.0,
            "LIKELY": 0.7,
            "UNCLEAR": 0.5,
            "UNLIKELY": 0.3,
            "NO": 0.0,
        }
        for verdict, score in verdict_map.items():
            if f"VERDICT: {verdict}" in response.upper():
                return score
        # Fallback: try to parse any verdict word
        for verdict, score in verdict_map.items():
            if verdict in response.upper().split("VERDICT")[-1][:20]:
                return score
        return 0.5
    except Exception as e:
        logger.warning(f"Visa AI scoring failed: {e}")
        return 0.5


def filter_visa(job: dict, llm_client=None, threshold: float = 0.5) -> tuple[bool, float]:
    """Returns (passes_filter, score). True if job likely sponsors visas."""
    score = visa_keyword_score(job.get("description", ""))

    # If keyword check is conclusive, skip AI
    if score == 0.0:
        return False, score
    if score == 1.0:
        return True, score

    # Ambiguous — use AI if available
    if llm_client and job.get("description"):
        score = visa_ai_score(job["description"], llm_client)

    return score >= threshold, score
