from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterator

from .config import get_settings
from .db import record_llm_call


class LLMUnavailable(RuntimeError):
    pass


def _safe_request_for_log(request: dict[str, Any]) -> dict[str, Any]:
    safe = dict(request)
    safe.pop("api_key", None)
    return safe


def _usage_to_dict(usage: Any) -> dict[str, Any] | None:
    if usage is None:
        return None
    if isinstance(usage, dict):
        return usage
    if hasattr(usage, "model_dump"):
        return usage.model_dump(mode="json")
    result: dict[str, Any] = {}
    for key in ("prompt_tokens", "completion_tokens", "total_tokens", "input_tokens", "output_tokens"):
        value = getattr(usage, key, None)
        if value is not None:
            result[key] = value
    return result or None


class DashScopeLLM:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.provider = "dashscope"
        self.model = self.settings.model

    @property
    def available(self) -> bool:
        return bool(self.settings.dashscope_api_key)

    def _client(self):
        if not self.settings.dashscope_api_key:
            raise LLMUnavailable("DASHSCOPE_API_KEY is not configured")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMUnavailable("openai package is not installed") from exc
        return OpenAI(
            api_key=self.settings.dashscope_api_key,
            base_url=self.settings.dashscope_base_url,
        )

    def complete(
        self,
        *,
        purpose: str,
        messages: list[dict[str, str]],
        json_mode: bool = False,
        temperature: float = 0.6,
    ) -> str:
        request: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "extra_body": {"enable_thinking": False},
        }
        if json_mode:
            request["response_format"] = {"type": "json_object"}

        started = datetime.now(timezone.utc)
        try:
            response = self._client().chat.completions.create(**request)
            text = response.choices[0].message.content or ""
            finished = datetime.now(timezone.utc)
            record_llm_call(
                purpose=purpose,
                provider=self.provider,
                model=self.model,
                request=_safe_request_for_log(request),
                response_text=text,
                response_json=response.model_dump(mode="json"),
                usage=_usage_to_dict(getattr(response, "usage", None)),
                status="ok",
                error=None,
                started_at=started,
                finished_at=finished,
            )
            return text
        except Exception as exc:
            finished = datetime.now(timezone.utc)
            record_llm_call(
                purpose=purpose,
                provider=self.provider,
                model=self.model,
                request=_safe_request_for_log(request),
                response_text=None,
                response_json=None,
                status="error",
                error=str(exc),
                started_at=started,
                finished_at=finished,
            )
            raise

    def stream(
        self,
        *,
        purpose: str,
        messages: list[dict[str, str]],
        temperature: float = 0.75,
    ) -> Iterator[str]:
        request: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
            "extra_body": {"enable_thinking": False},
        }
        started = datetime.now(timezone.utc)
        chunks: list[str] = []
        usage: dict[str, Any] | None = None
        try:
            response = self._client().chat.completions.create(**request)
            for chunk in response:
                chunk_usage = _usage_to_dict(getattr(chunk, "usage", None))
                if chunk_usage is not None:
                    usage = chunk_usage
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                content = getattr(delta, "content", None)
                if content:
                    chunks.append(content)
                    yield content
            finished = datetime.now(timezone.utc)
            record_llm_call(
                purpose=purpose,
                provider=self.provider,
                model=self.model,
                request=_safe_request_for_log(request),
                response_text="".join(chunks),
                response_json={"usage": usage} if usage is not None else None,
                usage=usage,
                status="ok",
                error=None,
                started_at=started,
                finished_at=finished,
            )
        except Exception as exc:
            finished = datetime.now(timezone.utc)
            record_llm_call(
                purpose=purpose,
                provider=self.provider,
                model=self.model,
                request=_safe_request_for_log(request),
                response_text="".join(chunks) or None,
                response_json=None,
                usage=usage,
                status="error",
                error=str(exc),
                started_at=started,
                finished_at=finished,
            )
            raise
