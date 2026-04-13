import logging

import requests

from .base import BaseApplier

logger = logging.getLogger(__name__)


class LeverApplier(BaseApplier):
    name = "lever"

    def apply(self, job: dict, cover_letter: str = None, answers: dict = None) -> dict:
        """Apply to a Lever job posting.

        Lever postings API application endpoint:
        POST https://api.lever.co/v0/postings/{company}/{posting_id}/apply
        """
        try:
            external_id = job.get("external_id", "")
            company = job.get("company", "")

            apply_url = f"https://api.lever.co/v0/postings/{company}/{external_id}/apply"

            resume_path = self._get_resume_path()

            # Lever expects specific field names
            form_data = {
                "name": f"{self.profile.get('first_name', '')} {self.profile.get('last_name', '')}",
                "email": self.profile.get("email", ""),
                "phone": self.profile.get("phone", ""),
                "org": self.profile.get("current_company", ""),
                "urls[LinkedIn]": self.profile.get("linkedin_url", ""),
                "urls[Portfolio]": self.profile.get("portfolio_url", ""),
            }

            if cover_letter:
                form_data["comments"] = cover_letter

            # Add custom question answers
            if answers:
                for idx, (question, answer) in enumerate(answers.items()):
                    form_data[f"cards[{idx}][field0]"] = answer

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
                logger.info(f"Lever: applied to {job['company']} - {job['title']}")
                return {"success": True, "status": "submitted", "error_msg": None, "answers": answers or {}}
            else:
                error = f"HTTP {resp.status_code}: {resp.text[:500]}"
                logger.warning(f"Lever: failed to apply to {job['company']}: {error}")
                return {"success": False, "status": "error", "error_msg": error, "answers": answers or {}}

        except FileNotFoundError as e:
            return {"success": False, "status": "error", "error_msg": str(e), "answers": {}}
        except Exception as e:
            logger.error(f"Lever apply error: {e}")
            return {"success": False, "status": "error", "error_msg": str(e), "answers": answers or {}}
