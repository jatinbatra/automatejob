import logging
import os

import requests

from .base import BaseApplier

logger = logging.getLogger(__name__)


class GreenhouseApplier(BaseApplier):
    name = "greenhouse"

    def apply(self, job: dict, cover_letter: str = None, answers: dict = None) -> dict:
        """Apply to a Greenhouse job posting.

        Greenhouse job board applications use multipart form POST to the job's
        application URL. The exact endpoint format is:
        POST https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{id}
        """
        try:
            # Greenhouse application URL pattern
            job_url = job.get("url", "")
            external_id = job.get("external_id", "")
            company = job.get("company", "")

            # Build the API application URL
            apply_url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs/{external_id}"

            resume_path = self._get_resume_path()

            # Build form data
            form_data = {
                "first_name": self.profile.get("first_name", ""),
                "last_name": self.profile.get("last_name", ""),
                "email": self.profile.get("email", ""),
                "phone": self.profile.get("phone", ""),
                "location": self.profile.get("location", ""),
                "linkedin_profile_url": self.profile.get("linkedin_url", ""),
                "website_url": self.profile.get("portfolio_url", ""),
            }

            if cover_letter:
                form_data["cover_letter"] = cover_letter

            # Add any custom question answers
            if answers:
                for question_id, answer in answers.items():
                    form_data[f"question_{question_id}"] = answer

            # Upload resume as file
            with open(resume_path, "rb") as f:
                files = {"resume": ("resume.pdf", f, "application/pdf")}
                resp = requests.post(
                    apply_url,
                    data=form_data,
                    files=files,
                    timeout=60,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                    },
                )

            if resp.status_code in (200, 201):
                logger.info(f"Greenhouse: applied to {job['company']} - {job['title']}")
                return {"success": True, "status": "submitted", "error_msg": None, "answers": answers or {}}
            else:
                error = f"HTTP {resp.status_code}: {resp.text[:500]}"
                logger.warning(f"Greenhouse: failed to apply to {job['company']}: {error}")
                return {"success": False, "status": "error", "error_msg": error, "answers": answers or {}}

        except FileNotFoundError as e:
            return {"success": False, "status": "error", "error_msg": str(e), "answers": {}}
        except Exception as e:
            logger.error(f"Greenhouse apply error: {e}")
            return {"success": False, "status": "error", "error_msg": str(e), "answers": answers or {}}
