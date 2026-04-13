import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """Abstract base for all job scrapers."""

    name: str = "base"

    def __init__(self, config: dict):
        self.config = config

    @abstractmethod
    def scrape(self) -> list[dict]:
        """Scrape jobs and return a list of job dicts.

        Each dict should have:
            - source: str (scraper name)
            - company: str
            - title: str
            - url: str (unique application/posting URL)
            - description: str (plain text or HTML)
            - location: str
            - posted_at: datetime or None
            - external_id: str or None
        """
        pass

    def _make_job(self, company, title, url, description="", location="",
                  posted_at=None, external_id=None) -> dict:
        return {
            "source": self.name,
            "company": company,
            "title": title,
            "url": url,
            "description": description,
            "location": location,
            "posted_at": posted_at,
            "external_id": external_id,
        }
