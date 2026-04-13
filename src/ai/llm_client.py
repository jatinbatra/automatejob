import logging
import os
import time

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class LLMClient:
    """Unified LLM client: tries Groq first, falls back to OpenRouter. Both free."""

    def __init__(self, config: dict = None):
        config = config or {}
        llm_config = config.get("llm", {})

        self.primary = llm_config.get("primary", "groq")
        self.fallback = llm_config.get("fallback", "openrouter")
        self.groq_model = llm_config.get("groq_model", "llama-3.3-70b-versatile")
        self.openrouter_model = llm_config.get("openrouter_model", "openrouter/free")

        self._groq_client = None
        self._openrouter_client = None

    def _get_groq_client(self):
        if self._groq_client is None:
            from groq import Groq
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                raise ValueError("GROQ_API_KEY not set in .env")
            self._groq_client = Groq(api_key=api_key)
        return self._groq_client

    def _get_openrouter_client(self):
        if self._openrouter_client is None:
            from openai import OpenAI
            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                raise ValueError("OPENROUTER_API_KEY not set in .env")
            self._openrouter_client = OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=api_key,
            )
        return self._openrouter_client

    def _call_groq(self, prompt: str, system_prompt: str = None) -> str:
        client = self._get_groq_client()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=self.groq_model,
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )
        return response.choices[0].message.content

    def _call_openrouter(self, prompt: str, system_prompt: str = None) -> str:
        client = self._get_openrouter_client()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=self.openrouter_model,
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )
        return response.choices[0].message.content

    def ask(self, prompt: str, system_prompt: str = None, max_retries: int = 3) -> str:
        """Send a prompt to LLM. Tries primary (Groq), falls back to OpenRouter."""
        providers = [
            (self.primary, self._call_groq if self.primary == "groq" else self._call_openrouter),
            (self.fallback, self._call_openrouter if self.fallback == "openrouter" else self._call_groq),
        ]

        last_error = None
        for provider_name, call_fn in providers:
            for attempt in range(max_retries):
                try:
                    result = call_fn(prompt, system_prompt)
                    return result.strip()
                except Exception as e:
                    last_error = e
                    error_str = str(e).lower()
                    # Rate limit — wait and retry
                    if "rate" in error_str or "429" in error_str:
                        wait = 2 ** (attempt + 1)
                        logger.warning(f"{provider_name} rate limited, waiting {wait}s (attempt {attempt + 1})")
                        time.sleep(wait)
                        continue
                    # API key issue or other non-retryable error — skip to fallback
                    logger.warning(f"{provider_name} error: {e}")
                    break

        raise RuntimeError(f"All LLM providers failed. Last error: {last_error}")
