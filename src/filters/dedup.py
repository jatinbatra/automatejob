import logging

from src.db.database import job_exists

logger = logging.getLogger(__name__)


def is_duplicate(session, job: dict) -> bool:
    """Check if this job URL already exists in our database."""
    return job_exists(session, job.get("url", ""))
