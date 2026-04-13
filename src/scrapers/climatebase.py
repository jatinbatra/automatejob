import logging

import requests
from bs4 import BeautifulSoup

from .base import BaseScraper

logger = logging.getLogger(__name__)

CLIMATEBASE_URL = "https://climatebase.org/jobs"


class ClimatebaseScraper(BaseScraper):
    name = "climatebase"

    def scrape(self) -> list[dict]:
        """Scrape Climatebase job listings for PM roles."""
        all_jobs = []
        try:
            jobs = self._scrape_listings()
            all_jobs.extend(jobs)
            logger.info(f"Climatebase: {len(jobs)} jobs found")
        except Exception as e:
            logger.error(f"Climatebase: scraping failed: {e}")
        return all_jobs

    def _scrape_listings(self) -> list[dict]:
        params = {
            "q": "product manager",
            "l": "",
            "p": 1,
        }

        resp = requests.get(CLIMATEBASE_URL, params=params, timeout=30, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")
        jobs = []

        # Climatebase renders job cards — parse them
        # Selectors may change; this is a best-effort approach
        job_cards = soup.select("a[href*='/jobs/']")

        seen_urls = set()
        for card in job_cards:
            href = card.get("href", "")
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            url = href if href.startswith("http") else f"https://climatebase.org{href}"

            # Try to extract text content from the card
            text_parts = card.get_text(separator="|", strip=True).split("|")
            title = text_parts[0] if text_parts else ""
            company = text_parts[1] if len(text_parts) > 1 else ""
            location = text_parts[2] if len(text_parts) > 2 else ""

            jobs.append(self._make_job(
                company=company,
                title=title,
                url=url,
                description="",  # Full description requires visiting job page
                location=location,
            ))

        return jobs
