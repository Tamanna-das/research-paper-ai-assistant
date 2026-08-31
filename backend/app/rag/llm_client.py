"""LLM client. Same one-file-swappable design as the embedder."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.errors import MissingApiKeyError, UpstreamServiceError


@runtime_checkable
class BaseLLM(Protocol):
    def complete(self, system_prompt: str, user_prompt: str) -> str: ...


class OpenAILLM:
    def __init__(self, settings):
        self.settings = settings
        self._client = None

    def _get_client(self):
        if not self.settings.openai_api_key:
            raise MissingApiKeyError(
                "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.settings.openai_api_key)
        return self._client

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        client = self._get_client()
        try:
            response = client.chat.completions.create(
                model=self.settings.llm_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=self.settings.llm_temperature,
                max_tokens=self.settings.llm_max_tokens,
            )
        except Exception as exc:
            raise UpstreamServiceError(f"LLM API call failed: {exc}") from exc
        content = response.choices[0].message.content
        return (content or "").strip()
