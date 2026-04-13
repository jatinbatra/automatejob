import logging
import time

import requests
from bs4 import BeautifulSoup

from .base import BaseScraper

logger = logging.getLogger(__name__)

# LinkedIn guest API — no auth needed, public job data
GUEST_SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"


class LinkedInScraper(BaseScraper):
    name = "linkedin"

    def scrape(self) -> list[dict]:
        """Scrape LinkedIn guest API for PM jobs with visa sponsorship filter."""
        all_jobs = []
        try:
            roles = self.config.get("target_roles", {}).get("include", ["product manager"])
            for role in roles[:3]:  # Limit to top 3 role queries to conserve rate limits
                jobs = self._search_jobs(role)
                all_jobs.extend(jobs)
                time.sleep(3)  # Respect rate limits between searches
            logger.info(f"LinkedIn: {len(all_jobs)} total jobs found")
        except Exception as e:
            logger.error(f"LinkedIn: scraping failed: {e}")
        return all_jobs

    def _search_jobs(self, keyword: str, max_pages: int = 5) -> list[dict]:
        jobs = []
        seen_urls = set()

        for page in range(max_pages):
            try:
                page_jobs = self._fetch_page(keyword, start=page * 25)
                if not page_jobs:
                    break
                for job in page_jobs:
                    if job["url"] not in seen_urls:
                        seen_urls.add(job["url"])
                        jobs.append(job)
                # Rate limit: wait between pages
                time.sleep(2)
            except Exception as e:
                logger.warning(f"LinkedIn page {page} failed for '{keyword}': {e}")
                break

        return jobs

    def _fetch_page(self, keyword: str, start: int = 0) -> list[dict]:
        params = {
            "keywords": keyword,
            "location": "United States",
            "f_SB2": "6",       # Visa sponsorship filter
            "f_WT": "2",        # Remote filter
            "start": start,
            "sortBy": "DD",     # Sort by date (most recent first)
        }

        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        }

        resp = requests.get(GUEST_SEARCH_URL, params=params, headers=headers, timeout=30)
        if resp.status_code == 429:
            logger.warning("LinkedIn: rate limited, backing off")
            time.sleep(60)
            return []
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")
        jobs = []

        cards = soup.select("div.base-card, li.result-card")
        for card in cards:
            title_el = card.select_one("h3.base-search-card__title, h3.result-card__title")
            company_el = card.select_one("h4.base-search-card__subtitle, h4.result-card__subtitle")
            location_el = card.select_one("span.job-search-card__location")
            link_el = card.select_one("a.base-card__full-link, a.result-card__full-link")
            time_el = card.select_one("time")

            title = title_el.get_text(strip=True) if title_el else ""
            company = company_el.get_text(strip=True) if company_el else ""
            location = location_el.get_text(strip=True) if location_el else ""
            url = link_el.get("href", "").split("?")[0] if link_el else ""
            posted_at = None
            if time_el and time_el.get("datetime"):
                from datetime import datetime
                try:
                    posted_at = datetime.fromisoformat(time_el["datetime"])
                except (ValueError, TypeError):
                    pass

            if url:
                jobs.append(self._make_job(
                    company=company,
                    title=title,
                    url=url,
                    description="",  # Full description requires visiting job page
                    location=location,
                    posted_at=posted_at,
                ))

        return jobs
