import logging

import requests

from .base import BaseScraper

logger = logging.getLogger(__name__)

API_BASE = "https://api.lever.co/v0/postings/{company}"


class LeverScraper(BaseScraper):
    name = "lever"

    def scrape(self) -> list[dict]:
        companies = self.config.get("lever", {})
        all_jobs = []

        for company_name, board_id in companies.items():
            try:
                jobs = self._scrape_company(company_name, board_id)
                all_jobs.extend(jobs)
                logger.info(f"Lever: {len(jobs)} jobs from {company_name}")
            except Exception as e:
                logger.error(f"Lever: failed to scrape {company_name}: {e}")

        return all_jobs

    def _scrape_company(self, company_name: str, board_id: str) -> list[dict]:
        url = API_BASE.format(company=board_id)
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        postings = resp.json()

        jobs = []
        for item in postings:
            title = item.get("text", "")
            job_url = item.get("hostedUrl", "") or item.get("applyUrl", "")
            location = ""
            categories = item.get("categories", {})
            if categories:
                location = categories.get("location", "")

            # Build description from lists
            desc_parts = []
            for section in item.get("lists", []):
                desc_parts.append(section.get("text", ""))
                desc_parts.append(section.get("content", ""))
            description = " ".join(filter(None, desc_parts))

            # Also grab the opening description
            if item.get("descriptionPlain"):
                description = item["descriptionPlain"] + " " + description

            external_id = item.get("id", "")
            posted_at = None
            if item.get("createdAt"):
                from datetime import datetime, timezone
                try:
                    posted_at = datetime.fromtimestamp(
                        item["createdAt"] / 1000, tz=timezone.utc
                    )
                except (ValueError, TypeError, OSError):
                    pass

            jobs.append(self._make_job(
                company=company_name,
                title=title,
                url=job_url,
                description=description,
                location=location,
                posted_at=posted_at,
                external_id=external_id,
            ))

        return jobs
