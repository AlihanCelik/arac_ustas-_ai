from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from typing import AsyncIterator, Dict, List

import httpx

from backend.app.core.config import Settings

logger = logging.getLogger("arac_ustasi.llm")


class LLMUnavailableError(RuntimeError):
    """LLM sunucusuna erişilemediğinde veya geçersiz yanıt döndüğünde fırlatılır."""


class BaseLLMProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    async def health_check(self) -> bool:
        ...

    @abstractmethod
    async def generate(self, messages: List[Dict[str, str]]) -> str:
        ...

    @abstractmethod
    async def stream(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]:
        ...

    async def aclose(self) -> None:
        """Paylaşımlı HTTP bağlantı havuzunu kapatır."""
        return None


class OllamaLLMProvider(BaseLLMProvider):
    """Yerel / sunucu Ollama sağlayıcısı (paylaşımlı httpx havuzu + keep_alive ile hızlı yanıt)."""

    def __init__(self, settings: Settings):
        self.provider_name = "ollama"
        self.model_name = settings.llm_model
        self.base_url = settings.ollama_url.rstrip("/")
        self.keep_alive = settings.ollama_keep_alive
        self.num_ctx = settings.llm_num_ctx
        self.max_tokens = settings.llm_max_tokens
        self.temperature = settings.llm_temperature
        self.timeout = settings.llm_timeout_seconds
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(self.timeout, connect=10.0),
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    def _payload(self, messages: List[Dict[str, str]], stream: bool) -> dict:
        return {
            "model": self.model_name,
            "stream": stream,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": self.temperature,
                "repeat_penalty": 1.0,
                "num_predict": self.max_tokens,
                "num_ctx": self.num_ctx,
            },
            "messages": messages,
        }

    async def health_check(self) -> bool:
        try:
            resp = await self._client.get("/api/tags", timeout=3.0)
            return resp.status_code == 200
        except Exception:
            return False

    async def generate(self, messages: List[Dict[str, str]]) -> str:
        try:
            resp = await self._client.post(
                "/api/chat",
                json=self._payload(messages, stream=False),
            )
            resp.raise_for_status()
            data = resp.json()
            return data["message"]["content"]
        except Exception as exc:
            logger.warning("Ollama generate hatası: %s", exc)
            raise LLMUnavailableError(
                f"Ollama sunucusuna ({self.base_url}) bağlanılamadı veya model yanıt vermedi: {exc}"
            ) from exc

    async def stream(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]:
        try:
            async with self._client.stream(
                "POST",
                "/api/chat",
                json=self._payload(messages, stream=True),
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    delta = chunk.get("message", {}).get("content", "")
                    if delta:
                        yield delta
                    if chunk.get("done"):
                        break
        except Exception as exc:
            logger.warning("Ollama stream hatası: %s", exc)
            raise LLMUnavailableError(
                f"Ollama akış bağlantısı ({self.base_url}) kurulamadı: {exc}"
            ) from exc


class OpenAICompatibleLLMProvider(BaseLLMProvider):
    """vLLM, LM Studio, OpenAI veya uyumlu GPU sunucuları için paylaşımlı async istemci."""

    def __init__(self, settings: Settings):
        self.provider_name = "openai_compatible"
        self.model_name = settings.llm_model
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key
        self.max_tokens = settings.llm_max_tokens
        self.temperature = settings.llm_temperature
        self.timeout = settings.llm_timeout_seconds
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=httpx.Timeout(self.timeout, connect=10.0),
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    def _payload(self, messages: List[Dict[str, str]], stream: bool) -> dict:
        return {
            "model": self.model_name,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": stream,
        }

    async def health_check(self) -> bool:
        try:
            resp = await self._client.get("/models", timeout=3.0)
            return resp.status_code == 200
        except Exception:
            return False

    async def generate(self, messages: List[Dict[str, str]]) -> str:
        try:
            resp = await self._client.post(
                "/chat/completions",
                json=self._payload(messages, stream=False),
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except Exception as exc:
            logger.warning("OpenAI-compatible generate hatası: %s", exc)
            raise LLMUnavailableError(
                f"LLM API sunucusuna ({self.base_url}) bağlanılamadı: {exc}"
            ) from exc

    async def stream(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]:
        try:
            async with self._client.stream(
                "POST",
                "/chat/completions",
                json=self._payload(messages, stream=True),
            ) as resp:
                resp.raise_for_status()
                async for raw_line in resp.aiter_lines():
                    if not raw_line or not raw_line.startswith("data:"):
                        continue
                    payload = raw_line[5:].strip()
                    if payload == "[DONE]":
                        break
                    chunk = json.loads(payload)
                    choices = chunk.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta", {}).get("content", "")
                        if delta:
                            yield delta
        except Exception as exc:
            logger.warning("OpenAI-compatible stream hatası: %s", exc)
            raise LLMUnavailableError(
                f"LLM API akış bağlantısı ({self.base_url}) kurulamadı: {exc}"
            ) from exc


def build_llm_provider(settings: Settings) -> BaseLLMProvider:
    if settings.llm_provider in ("openai_compatible", "vllm", "openai"):
        return OpenAICompatibleLLMProvider(settings)
    return OllamaLLMProvider(settings)
