import logging
import re

logger = logging.getLogger(__name__)

# Product Manager title patterns (case-insensitive matching)
PM_INCLUDE_PATTERNS = [
    r"product manager",
    r"product lead",
    r"product owner",
    r"senior pm\b",
    r"group pm\b",
    r"\bapm\b",
    r"associate product manager",
    r"technical product manager",
    r"product strategy",
    r"director.{0,10}product",
    r"vp.{0,10}product",
    r"head of product",
    r"chief product officer",
]

PM_EXCLUDE_PATTERNS = [
    r"product market(?:ing)?",
    r"product design(?:er)?",
    r"product analyst",
    r"product support",
    r"product engineer",
    r"production manager",
    r"production engineer",
    r"product development engineer",
]


def role_keyword_score(title: str) -> float:
    """Score a job title for PM role relevance. Returns 0.0-1.0."""
    if not title:
        return 0.0

    title_lower = title.lower()

    # Check exclusions first
    for pattern in PM_EXCLUDE_PATTERNS:
        if re.search(pattern, title_lower):
            return 0.0

    # Check inclusions
    for pattern in PM_INCLUDE_PATTERNS:
        if re.search(pattern, title_lower):
            return 1.0

    return 0.0


def role_ai_score(title: str, description: str, llm_client) -> float:
    """Use AI to assess if a job with an ambiguous title is actually a PM role."""
    prompt = f"""Is this a Product Manager role? Consider the title and description.

Title: {title}
Description (first 1500 chars): {description[:1500]}

Answer with exactly one of:
- YES (score 1.0) — this is clearly a Product Manager role
- MAYBE (score 0.5) — it has PM-like responsibilities but different title
- NO (score 0.0) — this is not a PM role

Reply in this exact format:
VERDICT: <YES/MAYBE/NO>"""

    try:
        response = llm_client.ask(prompt)
        if "VERDICT: YES" in response.upper():
            return 1.0
        if "VERDICT: MAYBE" in response.upper():
            return 0.5
        return 0.0
    except Exception as e:
        logger.warning(f"Role AI scoring failed: {e}")
        return 0.0


def filter_role(job: dict, config: dict, llm_client=None) -> tuple[bool, float]:
    """Returns (passes_filter, score). True if job matches PM role criteria."""
    title = job.get("title", "")

    # Check user-configured include/exclude lists first
    target_roles = config.get("target_roles", {})
    include = target_roles.get("include", [])
    exclude = target_roles.get("exclude", [])

    title_lower = title.lower()

    for pattern in exclude:
        if pattern.lower() in title_lower:
            return False, 0.0

    for pattern in include:
        if pattern.lower() in title_lower:
            return True, 1.0

    # Fall back to built-in patterns
    score = role_keyword_score(title)
    if score > 0:
        return True, score

    # If there's a description and AI is available, try AI
    if llm_client and job.get("description"):
        score = role_ai_score(title, job["description"], llm_client)
        return score >= 0.5, score

    return False, 0.0
