import logging

import requests
from bs4 import BeautifulSoup

from .base import BaseScraper

logger = logging.getLogger(__name__)

BASE_URL = "https://www.climatetechlist.com"


class ClimateTechListScraper(BaseScraper):
    name = "climatetechlist"

    def scrape(self) -> list[dict]:
        """Scrape ClimateTechList for PM roles."""
        all_jobs = []
        try:
            jobs = self._scrape_listings()
            all_jobs.extend(jobs)
            logger.info(f"ClimateTechList: {len(jobs)} jobs found")
        except Exception as e:
            logger.error(f"ClimateTechList: scraping failed: {e}")
        return all_jobs

    def _scrape_listings(self) -> list[dict]:
        search_url = f"{BASE_URL}/jobs"
        params = {"q": "product manager"}

        resp = requests.get(search_url, params=params, timeout=30, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")
        jobs = []

        # ClimateTechList job rows — parse table or card elements
        job_rows = soup.select("tr[class*='job'], div[class*='job'], a[href*='/jobs/']")

        seen_urls = set()
        for row in job_rows:
            # Try to find link
            link = row if row.name == "a" else row.select_one("a[href]")
            if not link:
                continue

            href = link.get("href", "")
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            url = href if href.startswith("http") else f"{BASE_URL}{href}"

            text_parts = row.get_text(separator="|", strip=True).split("|")
            title = text_parts[0] if text_parts else ""
            company = text_parts[1] if len(text_parts) > 1 else ""
            location = text_parts[2] if len(text_parts) > 2 else ""

            jobs.append(self._make_job(
                company=company,
                title=title,
                url=url,
                description="",
                location=location,
            ))

        return jobs
