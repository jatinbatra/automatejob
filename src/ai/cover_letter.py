import logging
import os

logger = logging.getLogger(__name__)

RESUME_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "resume.txt")
TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "cover_letter_template.txt")


def _load_resume() -> str:
    if os.path.exists(RESUME_PATH):
        with open(RESUME_PATH, "r") as f:
            return f.read()
    return ""


def _load_template() -> str:
    if os.path.exists(TEMPLATE_PATH):
        with open(TEMPLATE_PATH, "r") as f:
            return f.read()
    return ""


def generate_cover_letter(job: dict, llm_client, profile: dict = None) -> str:
    """Generate a tailored cover letter for a specific job posting."""
    resume_text = _load_resume()
    template = _load_template()

    company = job.get("company", "the company")
    title = job.get("title", "the role")
    description = job.get("description", "")[:3000]

    system_prompt = """You are a professional cover letter writer for Product Manager roles.
Write concise, compelling cover letters that:
- Are 3 short paragraphs max (under 250 words total)
- Highlight relevant PM experience from the resume
- Show genuine interest in the company's mission/product
- Connect past experience to the specific role requirements
- Sound natural and human, not generic
- Do NOT mention visa status or work authorization
- Do NOT use buzzwords like "synergy", "leverage", "paradigm"
- Start with a specific hook, not "I am writing to express my interest"
"""

    prompt = f"""Write a tailored cover letter for this job application.

RESUME:
{resume_text[:2000]}

JOB DETAILS:
Company: {company}
Title: {title}
Description: {description}

{"REFERENCE TEMPLATE (use as style guide, not copy):" + chr(10) + template if template else ""}

Write the cover letter now. 3 paragraphs max, under 250 words."""

    try:
        letter = llm_client.ask(prompt, system_prompt=system_prompt)
        return letter
    except Exception as e:
        logger.error(f"Cover letter generation failed: {e}")
        # Return template as fallback
        if template:
            return template.replace("{company}", company).replace("{title}", title)
        return ""
