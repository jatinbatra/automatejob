import logging

from src.filters.role_filter import filter_role
from src.filters.visa_filter import filter_visa

logger = logging.getLogger(__name__)


def score_job(job: dict, config: dict, llm_client=None) -> dict:
    """Score a job on role match and visa sponsorship. Returns updated job dict."""
    # Role matching
    role_pass, role_score = filter_role(job, config, llm_client)
    job["role_score"] = role_score

    # Visa sponsorship
    visa_pass, visa_score = filter_visa(job, llm_client)
    job["visa_score"] = visa_score

    # Set status based on filters
    if role_pass and visa_pass:
        job["status"] = "filtered"  # Ready to apply
    else:
        job["status"] = "skipped"
        reasons = []
        if not role_pass:
            reasons.append(f"role_score={role_score:.1f}")
        if not visa_pass:
            reasons.append(f"visa_score={visa_score:.1f}")
        logger.info(f"Skipped: {job['company']} - {job['title']} ({', '.join(reasons)})")

    return job
