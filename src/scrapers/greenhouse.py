import logging
from html import unescape
from re import sub as re_sub

import requests

from .base import BaseScraper

logger = logging.getLogger(__name__)

API_BASE = "https://api.greenhouse.io/v1/boards/{board_id}/jobs"


def strip_html(html: str) -> str:
    """Remove HTML tags and decode entities."""
    text = re_sub(r"<[^>]+>", " ", html)
    text = unescape(text)
    return " ".join(text.split())


class GreenhouseScraper(BaseScraper):
    name = "greenhouse"

    def scrape(self) -> list[dict]:
        companies = self.config.get("greenhouse", {})
        all_jobs = []

        for company_name, board_id in companies.items():
            try:
                jobs = self._scrape_company(company_name, board_id)
                all_jobs.extend(jobs)
                logger.info(f"Greenhouse: {len(jobs)} jobs from {company_name}")
            except Exception as e:
                logger.error(f"Greenhouse: failed to scrape {company_name}: {e}")

        return all_jobs

    def _scrape_company(self, company_name: str, board_id: str) -> list[dict]:
        url = API_BASE.format(board_id=board_id)
        resp = requests.get(url, params={"content": "true"}, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        jobs = []
        for item in data.get("jobs", []):
            title = item.get("title", "")
            job_url = item.get("absolute_url", "")
            location_name = ""
            if item.get("location"):
                location_name = item["location"].get("name", "")
            description = strip_html(item.get("content", ""))
            external_id = str(item.get("id", ""))
            posted_at = None
            if item.get("updated_at"):
                from datetime import datetime
                try:
                    posted_at = datetime.fromisoformat(
                        item["updated_at"].replace("Z", "+00:00")
                    )
                except (ValueError, TypeError):
                    pass

            jobs.append(self._make_job(
                company=company_name,
                title=title,
                url=job_url,
                description=description,
                location=location_name,
                posted_at=posted_at,
                external_id=external_id,
            ))

        return jobs
