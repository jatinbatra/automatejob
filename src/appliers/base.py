import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class BaseApplier(ABC):
    """Abstract base for all job appliers."""

    name: str = "base"

    def __init__(self, config: dict, llm_client=None):
        self.config = config
        self.profile = config.get("profile", {})
        self.llm_client = llm_client

    @abstractmethod
    def apply(self, job: dict, cover_letter: str = None, answers: dict = None) -> dict:
        """Submit an application for a job.

        Returns dict with:
            - success: bool
            - status: str ("submitted" or "error")
            - error_msg: str or None
            - answers: dict of Q&A pairs that were submitted
        """
        pass

    def _get_resume_path(self) -> str:
        import os
        path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "resume.pdf")
        if not os.path.exists(path):
            raise FileNotFoundError(f"Resume not found at {path}. Place your resume.pdf in the data/ folder.")
        return path
