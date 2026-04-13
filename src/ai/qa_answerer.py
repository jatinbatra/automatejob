import logging
import os

import yaml

logger = logging.getLogger(__name__)

_CONFIG_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "config")
QA_CONFIG_PATH = os.path.join(_CONFIG_DIR, "qa_answers.yaml")
QA_CONFIG_EXAMPLE_PATH = os.path.join(_CONFIG_DIR, "qa_answers.example.yaml")
RESUME_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "resume.txt")


def _load_qa_config() -> dict:
    path = QA_CONFIG_PATH if os.path.exists(QA_CONFIG_PATH) else QA_CONFIG_EXAMPLE_PATH
    if os.path.exists(path):
        with open(path, "r") as f:
            return yaml.safe_load(f) or {}
    return {}


def _load_resume() -> str:
    if os.path.exists(RESUME_PATH):
        with open(RESUME_PATH, "r") as f:
            return f.read()
    return ""


def _find_preset_answer(question: str, qa_config: dict) -> str | None:
    """Look for a pre-configured answer in qa_answers.yaml."""
    question_lower = question.lower().strip()

    # Check exact matches in all categories
    for category, qa_pairs in qa_config.items():
        if category == "keyword_matches":
            continue
        if isinstance(qa_pairs, dict):
            for q, a in qa_pairs.items():
                if q.lower().strip() == question_lower:
                    return str(a)

    # Check keyword matches
    keyword_matches = qa_config.get("keyword_matches", {})
    for keyword, answer in keyword_matches.items():
        if keyword.lower() in question_lower:
            return str(answer)

    return None


def answer_question(question: str, llm_client=None, job: dict = None) -> str:
    """Answer a screening question. Checks presets first, then uses AI."""
    qa_config = _load_qa_config()

    # Try preset answer first
    preset = _find_preset_answer(question, qa_config)
    if preset is not None:
        logger.info(f"QA: preset answer for '{question[:50]}...'")
        return preset

    # Use AI if available
    if llm_client:
        return _ai_answer(question, llm_client, job)

    return ""


def _ai_answer(question: str, llm_client, job: dict = None) -> str:
    """Use AI to generate an answer based on resume context."""
    resume_text = _load_resume()

    job_context = ""
    if job:
        job_context = f"""
Company: {job.get('company', '')}
Role: {job.get('title', '')}
Description: {job.get('description', '')[:1000]}"""

    system_prompt = """You are helping fill out a job application for a Product Manager role.
Answer the screening question based on the resume provided.
Keep answers concise (1-3 sentences max).
Be honest and professional.
If unsure, give a reasonable answer that presents the candidate well.
For visa/work authorization: the candidate is on F1 STEM OPT and is authorized to work in the US."""

    prompt = f"""Answer this job application screening question:

Question: {question}

RESUME:
{resume_text[:2000]}

{f"JOB CONTEXT:{job_context}" if job_context else ""}

Provide ONLY the answer, no explanation or preamble."""

    try:
        answer = llm_client.ask(prompt, system_prompt=system_prompt)
        # Clean up — remove quotes and excess whitespace
        answer = answer.strip().strip('"').strip("'")
        return answer
    except Exception as e:
        logger.error(f"AI Q&A failed for '{question[:50]}': {e}")
        return ""


def answer_questions_batch(questions: list[str], llm_client=None, job: dict = None) -> dict:
    """Answer multiple screening questions. Returns {question: answer} dict."""
    results = {}
    for q in questions:
        results[q] = answer_question(q, llm_client, job)
    return results
