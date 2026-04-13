import json
import logging
import os
import random
import time

from .base import BaseApplier

logger = logging.getLogger(__name__)

COOKIES_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "cookies", "linkedin.json")


class LinkedInApplier(BaseApplier):
    name = "linkedin"

    def apply(self, job: dict, cover_letter: str = None, answers: dict = None) -> dict:
        """Apply to a LinkedIn job using Playwright browser automation.

        Requires one-time manual login to save cookies. After that,
        uses saved cookies for Easy Apply automation.
        """
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return {
                "success": False,
                "status": "error",
                "error_msg": "Playwright not installed. Run: pip install playwright && playwright install chromium",
                "answers": {},
            }

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                               "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )

                # Load saved cookies
                if os.path.exists(COOKIES_PATH):
                    with open(COOKIES_PATH, "r") as f:
                        cookies = json.load(f)
                    context.add_cookies(cookies)
                else:
                    browser.close()
                    return {
                        "success": False,
                        "status": "error",
                        "error_msg": f"LinkedIn cookies not found. Run the login helper first to save cookies at {COOKIES_PATH}",
                        "answers": {},
                    }

                page = context.new_page()
                job_url = job.get("url", "")
                page.goto(job_url, wait_until="networkidle", timeout=30000)

                # Random human-like delay
                time.sleep(random.uniform(2, 5))

                # Look for Easy Apply button
                easy_apply_btn = page.locator("button.jobs-apply-button, button:has-text('Easy Apply')")
                if easy_apply_btn.count() == 0:
                    browser.close()
                    return {
                        "success": False,
                        "status": "error",
                        "error_msg": "No Easy Apply button found — may require external application",
                        "answers": {},
                    }

                easy_apply_btn.first.click()
                time.sleep(random.uniform(1, 3))

                # Handle multi-step Easy Apply form
                submitted = self._fill_and_submit(page, job, answers or {})

                # Save updated cookies
                cookies = context.cookies()
                os.makedirs(os.path.dirname(COOKIES_PATH), exist_ok=True)
                with open(COOKIES_PATH, "w") as f:
                    json.dump(cookies, f)

                browser.close()

                if submitted:
                    logger.info(f"LinkedIn: applied to {job['company']} - {job['title']}")
                    return {"success": True, "status": "submitted", "error_msg": None, "answers": answers or {}}
                else:
                    return {"success": False, "status": "error", "error_msg": "Form submission failed or incomplete", "answers": answers or {}}

        except Exception as e:
            logger.error(f"LinkedIn apply error: {e}")
            return {"success": False, "status": "error", "error_msg": str(e), "answers": answers or {}}

    def _fill_and_submit(self, page, job: dict, answers: dict) -> bool:
        """Walk through LinkedIn Easy Apply multi-step form."""
        max_steps = 10  # Safety limit

        for step in range(max_steps):
            time.sleep(random.uniform(1, 3))

            # Fill text inputs that are empty
            inputs = page.locator("input[type='text']:not([readonly])")
            for i in range(inputs.count()):
                inp = inputs.nth(i)
                label = inp.get_attribute("aria-label") or ""
                current_val = inp.input_value()
                if not current_val:
                    fill_value = self._get_field_value(label)
                    if fill_value:
                        inp.fill(fill_value)

            # Fill textareas (cover letter, additional info)
            textareas = page.locator("textarea:not([readonly])")
            for i in range(textareas.count()):
                ta = textareas.nth(i)
                label = ta.get_attribute("aria-label") or ""
                if not ta.input_value():
                    fill_value = self._get_field_value(label)
                    if fill_value:
                        ta.fill(fill_value)

            # Handle radio buttons / select dropdowns for screening questions
            selects = page.locator("select")
            for i in range(selects.count()):
                sel = selects.nth(i)
                label = sel.get_attribute("aria-label") or ""
                answer = self._get_screening_answer(label, answers)
                if answer:
                    sel.select_option(label=answer)

            # Check for Submit button (final step)
            submit_btn = page.locator("button:has-text('Submit application'), button:has-text('Submit')")
            if submit_btn.count() > 0:
                submit_btn.first.click()
                time.sleep(2)
                return True

            # Look for Next button (multi-step)
            next_btn = page.locator("button:has-text('Next'), button:has-text('Continue'), button:has-text('Review')")
            if next_btn.count() > 0:
                next_btn.first.click()
                continue

            # No next or submit button found
            break

        return False

    def _get_field_value(self, label: str) -> str:
        """Map form field labels to profile values."""
        label_lower = label.lower()
        mappings = {
            "first name": self.profile.get("first_name", ""),
            "last name": self.profile.get("last_name", ""),
            "email": self.profile.get("email", ""),
            "phone": self.profile.get("phone", ""),
            "mobile": self.profile.get("phone", ""),
            "city": self.profile.get("location", ""),
            "location": self.profile.get("location", ""),
            "linkedin": self.profile.get("linkedin_url", ""),
            "website": self.profile.get("portfolio_url", ""),
            "portfolio": self.profile.get("portfolio_url", ""),
        }
        for key, value in mappings.items():
            if key in label_lower:
                return value
        return ""

    def _get_screening_answer(self, label: str, answers: dict) -> str:
        """Get answer for a screening question."""
        label_lower = label.lower()
        # Check provided answers dict first
        for q, a in answers.items():
            if q.lower() in label_lower or label_lower in q.lower():
                return a
        # Common defaults
        if "sponsor" in label_lower or "visa" in label_lower:
            return "Yes"
        if "authorized" in label_lower or "legally" in label_lower:
            return "Yes"
        return ""


def linkedin_login_helper():
    """Interactive helper to log in to LinkedIn and save cookies.
    Run this once: python -c 'from src.appliers.linkedin import linkedin_login_helper; linkedin_login_helper()'
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Install playwright first: pip install playwright && playwright install chromium")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # Visible browser for manual login
        context = browser.new_context()
        page = context.new_page()

        page.goto("https://www.linkedin.com/login")
        print("\n=== LinkedIn Login Helper ===")
        print("1. Log in to LinkedIn in the browser window that just opened")
        print("2. Complete any 2FA if prompted")
        print("3. Once you see your LinkedIn feed, press Enter here...")
        input("\nPress Enter after logging in: ")

        # Save cookies
        cookies = context.cookies()
        os.makedirs(os.path.dirname(COOKIES_PATH), exist_ok=True)
        with open(COOKIES_PATH, "w") as f:
            json.dump(cookies, f)

        print(f"Cookies saved to {COOKIES_PATH}")
        browser.close()
