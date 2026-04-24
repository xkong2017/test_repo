"""Thin wrapper around an OpenAI-compatible vLLM endpoint."""
import asyncio
import json
from typing import Any

from openai import AsyncOpenAI
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from .logger import get_logger
from .rate_limiter import SemaphorePool

logger = get_logger(__name__)


class LLMClient:
    def __init__(self, cfg: dict):
        self.model = cfg["model"]
        self.max_tokens = cfg.get("max_tokens", 4096)
        self.temperature = cfg.get("temperature", 0.1)
        self.timeout = cfg.get("timeout", 120)
        self._pool = SemaphorePool(cfg.get("max_concurrent_calls", 3))
        self._client = AsyncOpenAI(
            base_url=cfg["base_url"],
            api_key=cfg.get("api_key", "not-needed"),
            timeout=self.timeout,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=4, max=30),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def _call(self, messages: list[dict], **kwargs) -> str:
        async with self._pool:
            resp = await self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                temperature=kwargs.get("temperature", self.temperature),
            )
        return resp.choices[0].message.content or ""

    async def complete(self, system: str, user: str, **kwargs) -> str:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        try:
            return await self._call(messages, **kwargs)
        except Exception as exc:
            logger.error("LLM call failed: %s", exc)
            raise

    async def complete_json(self, system: str, user: str, **kwargs) -> Any:
        """Call the LLM and parse response as JSON. Strips markdown fences."""
        raw = await self.complete(
            system,
            user + "\n\nRespond ONLY with valid JSON, no markdown fences.",
            **kwargs,
        )
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```", 2)[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.rsplit("```", 1)[0]
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("JSON parse failed (%s). Raw: %.200s", exc, raw)
            return None

    async def batch_complete_json(
        self, system: str, prompts: list[str], **kwargs
    ) -> list[Any]:
        """Run multiple prompts concurrently and collect JSON results."""
        tasks = [self.complete_json(system, p, **kwargs) for p in prompts]
        return await asyncio.gather(*tasks, return_exceptions=False)
