"""AutomateJob — Automated Job Application Pipeline

Usage:
    python -m src.main              # Run the full automation loop
    python -m src.main --once       # Run one cycle then exit
    python -m src.main --dry-run    # Scrape and filter but don't submit applications
"""

import argparse
import logging
import os
import sys
import time

import yaml
from dotenv import load_dotenv

load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ai.cover_letter import generate_cover_letter
from src.ai.job_scorer import score_job
from src.ai.llm_client import LLMClient
from src.ai.qa_answerer import answer_question
from src.appliers.greenhouse import GreenhouseApplier
from src.appliers.lever import LeverApplier
from src.appliers.linkedin import LinkedInApplier
from src.db.database import (
    get_new_jobs,
    get_session,
    get_stats,
    init_db,
    log_event,
    save_application,
    save_job,
)
from src.filters.dedup import is_duplicate
from src.scrapers.climatebase import ClimatebaseScraper
from src.scrapers.climatetechlist import ClimateTechListScraper
from src.scrapers.greenhouse import GreenhouseScraper
from src.scrapers.lever import LeverScraper
from src.scrapers.linkedin import LinkedInScraper
from src.utils.notifier import notify
from src.utils.rate_limiter import RateLimiter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("automatejob.log"),
    ],
)
logger = logging.getLogger(__name__)


def load_config() -> dict:
    config_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
    config = {}

    for filename in ["settings.yaml", "companies.yaml", "qa_answers.yaml"]:
        path = os.path.join(config_dir, filename)
        example_path = os.path.join(config_dir, filename.replace(".yaml", ".example.yaml"))
        # Use real config if exists, otherwise fall back to .example template
        chosen = path if os.path.exists(path) else example_path
        if os.path.exists(chosen):
            with open(chosen, "r") as f:
                data = yaml.safe_load(f) or {}
                config.update(data)

    return config


def run_scrapers(config: dict) -> list[dict]:
    """Run all enabled scrapers and collect job listings."""
    platforms = config.get("automation", {}).get("platforms", {})
    all_jobs = []

    scrapers = []
    if platforms.get("greenhouse", True):
        scrapers.append(GreenhouseScraper(config))
    if platforms.get("lever", True):
        scrapers.append(LeverScraper(config))
    if platforms.get("climatebase", True):
        scrapers.append(ClimatebaseScraper(config))
    if platforms.get("climatetechlist", True):
        scrapers.append(ClimateTechListScraper(config))
    if platforms.get("linkedin", True):
        scrapers.append(LinkedInScraper(config))

    for scraper in scrapers:
        try:
            jobs = scraper.scrape()
            all_jobs.extend(jobs)
            logger.info(f"Scraper {scraper.name}: found {len(jobs)} jobs")
        except Exception as e:
            logger.error(f"Scraper {scraper.name} failed: {e}")

    return all_jobs


def filter_and_score(jobs: list[dict], session, config: dict, llm_client) -> list[dict]:
    """Filter out duplicates and score jobs on role match + visa sponsorship."""
    filtered = []

    for job in jobs:
        # Skip duplicates
        if is_duplicate(session, job):
            continue

        # Score the job (role match + visa filter)
        scored_job = score_job(job, config, llm_client)

        # Save to database
        saved = save_job(session, scored_job)
        if saved and scored_job["status"] == "filtered":
            filtered.append(scored_job)

    logger.info(f"Filter: {len(filtered)} jobs passed out of {len(jobs)} scraped")
    return filtered


def apply_to_jobs(jobs: list[dict], session, config: dict, llm_client,
                  rate_limiter: RateLimiter, dry_run: bool = False) -> int:
    """Apply to filtered jobs. Returns count of successful applications."""
    max_per_day = config.get("automation", {}).get("max_applications_per_day", 50)
    applied_count = 0

    # Initialize appliers
    appliers = {
        "greenhouse": GreenhouseApplier(config, llm_client),
        "lever": LeverApplier(config, llm_client),
        "linkedin": LinkedInApplier(config, llm_client),
    }

    for job in jobs:
        # Check daily limit
        if applied_count >= max_per_day:
            logger.info(f"Daily application limit reached ({max_per_day})")
            break

        source = job.get("source", "")
        applier = appliers.get(source)

        if not applier:
            logger.warning(f"No applier for source: {source}")
            continue

        # Check rate limits
        if not rate_limiter.can_proceed(source):
            logger.info(f"Rate limited for {source}, skipping")
            continue

        # Generate cover letter
        cover_letter = ""
        try:
            cover_letter = generate_cover_letter(job, llm_client, config.get("profile"))
        except Exception as e:
            logger.warning(f"Cover letter generation failed: {e}")

        if dry_run:
            logger.info(f"[DRY RUN] Would apply to: {job['company']} - {job['title']} ({source})")
            applied_count += 1
            continue

        # Submit application
        result = applier.apply(job, cover_letter=cover_letter)

        # Record in database
        job_record = session.query(__import__('src.db.models', fromlist=['Job']).Job).filter_by(url=job["url"]).first()
        if job_record:
            save_application(
                session,
                job_id=job_record.id,
                cover_letter=cover_letter,
                answers=result.get("answers"),
                status=result.get("status", "error"),
                error_msg=result.get("error_msg"),
            )

        if result.get("success"):
            applied_count += 1
            notify(f"Applied to {job['company']} - {job['title']}")
        else:
            notify(f"Failed to apply to {job['company']}: {result.get('error_msg', 'unknown')}", level="warning")

        # Rate limit delay
        rate_limiter.record(source)
        rate_limiter.wait(source)

    return applied_count


def run_cycle(config: dict, llm_client, rate_limiter: RateLimiter,
              dry_run: bool = False):
    """Run one complete scrape → filter → apply cycle."""
    logger.info("=== Starting new cycle ===")
    session = get_session()

    try:
        # 1. Scrape
        jobs = run_scrapers(config)
        log_event(session, f"Scraped {len(jobs)} jobs", source="scraper")

        # 2. Filter and score
        filtered = filter_and_score(jobs, session, config, llm_client)
        log_event(session, f"Filtered to {len(filtered)} matching jobs", source="filter")

        # 3. Also grab any previously filtered but not yet applied jobs
        pending = get_new_jobs(session)
        # Merge: filtered (new) + pending (from previous cycles)
        all_to_apply = filtered
        pending_urls = {j.url for j in pending}
        for p in pending:
            if p.url not in {j["url"] for j in filtered}:
                all_to_apply.append({
                    "source": p.source,
                    "company": p.company,
                    "title": p.title,
                    "url": p.url,
                    "description": p.description or "",
                    "location": p.location or "",
                    "external_id": p.external_id or "",
                })

        # 4. Apply
        applied = apply_to_jobs(all_to_apply, session, config, llm_client, rate_limiter, dry_run)
        log_event(session, f"Applied to {applied} jobs", source="applier")

        # 5. Stats
        stats = get_stats(session)
        logger.info(f"Cycle complete. Stats: {stats}")

    except Exception as e:
        logger.error(f"Cycle failed: {e}")
        log_event(session, f"Cycle error: {e}", level="ERROR", source="main")
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(description="AutomateJob - Automated Job Applications")
    parser.add_argument("--once", action="store_true", help="Run one cycle then exit")
    parser.add_argument("--dry-run", action="store_true", help="Scrape and filter but don't submit")
    args = parser.parse_args()

    # Load config
    config = load_config()
    logger.info("Config loaded")

    # Validate profile
    profile = config.get("profile", {})
    if not profile.get("email"):
        logger.error("Profile email not set in config/settings.yaml. Please fill in your profile.")
        sys.exit(1)

    # Initialize components
    init_db()
    llm_client = LLMClient(config)
    rate_limiter = RateLimiter()

    logger.info("AutomateJob started" + (" (DRY RUN)" if args.dry_run else ""))

    if args.once:
        run_cycle(config, llm_client, rate_limiter, dry_run=args.dry_run)
    else:
        poll_interval = config.get("automation", {}).get("poll_interval_minutes", 15)
        logger.info(f"Running continuously, polling every {poll_interval} minutes")

        while True:
            run_cycle(config, llm_client, rate_limiter, dry_run=args.dry_run)
            logger.info(f"Sleeping for {poll_interval} minutes...")
            time.sleep(poll_interval * 60)


if __name__ == "__main__":
    main()
