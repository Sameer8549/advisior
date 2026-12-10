"""Groq async client: model validation, chat (sync/stream), structured outputs, tools, and STT."""

from __future__ import annotations

import inspect
import json
import logging
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings
from app.providers.base import BaseProviderClient, ProbeResult, ProviderError, ProviderResult

logger = logging.getLogger("advisior.providers.groq")

SchemaT = TypeVar("SchemaT", bound=BaseModel)

# Per https://console.groq.com/docs/structured-outputs
STRICT_JSON_SCHEMA_MODELS = {
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "moonshotai/kimi-k2-instruct-0905",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "qwen/qwen3-32b",
}


class ChatCompletionData(BaseModel):
    model: str
    content: str
    finish_reason: str | None = None
    usage: dict[str, Any] = Field(default_factory=dict)
    tool_records: list[dict[str, Any]] = Field(default_factory=list)


class TranscriptData(BaseModel):
    text: str
    language: str | None = None


@dataclass(frozen=True)
class AllowedTool:
    """Allow-listed read-only function callable by Groq tool-use."""

    name: str
    description: str
    args_schema: type[BaseModel]
    fn: Callable[[BaseModel], Any]
    read_only: bool = True


def _enforce_strict_schema(node: Any) -> Any:
    """Recursively enforce additionalProperties=false and all properties required for strict json_schema."""
    if isinstance(node, dict):
        out = {k: _enforce_strict_schema(v) for k, v in node.items()}
        if out.get("type") == "object" and "properties" in out:
            out["additionalProperties"] = False
            out["required"] = list(out["properties"].keys())
        return out
    if isinstance(node, list):
        return [_enforce_strict_schema(item) for item in node]
    return node


class GroqClient(BaseProviderClient):
    """Async Groq OpenAI-compatible client."""

    provider_name = "groq"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
    ) -> None:
        super().__init__(
            base_url=settings.GROQ_BASE_URL,
            api_key=settings.GROQ_API_KEY,
            secrets=settings.secret_values(),
            timeout_s=settings.PROVIDER_TIMEOUT_SECONDS,
            max_concurrency=6,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            transport=transport,
        )
        self.settings = settings
        self.available_models: list[str] = []
        self.missing_models: list[str] = []
        self.models_checked: bool = False

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def _headers(self) -> dict[str, str]:
        return {}

    def configured_models(self) -> list[str]:
        return [
            self.settings.GROQ_MODEL_REASONING,
            self.settings.GROQ_MODEL_FAST,
            self.settings.GROQ_MODEL_STT,
            self.settings.GROQ_MODEL_GUARD,
        ]

    async def list_models(self) -> ProviderResult[list[str]]:
        payload, latency_ms = await self.request_json(
            "GET",
            "/models",
            idempotent=True,
            headers=self._headers(),
        )
        raw_items = payload.get("data")
        if not isinstance(raw_items, list):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Groq /models response missing 'data' list.",
                secrets=self._secrets,
            )
        model_ids = sorted(str(item["id"]) for item in raw_items if isinstance(item, dict) and "id" in item)
        self.available_models = model_ids
        return ProviderResult(provider=self.provider_name, data=model_ids, latency_ms=latency_ms)

    async def validate_models(self) -> list[str]:
        """Call GET /models at startup and warn loudly if any configured model ID is missing."""
        if not self.configured:
            self.models_checked = False
            self.missing_models = []
            return []

        res = await self.list_models()
        available_set = set(res.data)
        missing = [m for m in self.configured_models() if m and m not in available_set]
        self.missing_models = missing
        self.models_checked = True
        if missing:
            logger.warning(
                "Groq configured model IDs missing from /openai/v1/models: %s",
                ", ".join(missing),
            )
        return missing

    async def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> ProviderResult[ChatCompletionData]:
        chosen = model or self.settings.GROQ_MODEL_REASONING
        payload, latency_ms = await self.request_json(
            "POST",
            "/chat/completions",
            idempotent=False,
            headers=self._headers(),
            json_body={
                "model": chosen,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
        )
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Groq chat response missing choices.",
                secrets=self._secrets,
            )
        first = choices[0]
        msg = first.get("message") or {}
        content = msg.get("content")
        if not isinstance(content, str):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Groq chat choice missing string content.",
                secrets=self._secrets,
            )
        return ProviderResult(
            provider=self.provider_name,
            data=ChatCompletionData(
                model=str(payload.get("model", chosen)),
                content=content,
                finish_reason=first.get("finish_reason"),
                usage=payload.get("usage") or {},
            ),
            latency_ms=latency_ms,
        )

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> AsyncIterator[str]:
        """Stream chat completion text deltas via SSE."""
        if not self.configured:
            raise ProviderError(
                provider=self.provider_name,
                code="unconfigured",
                message="groq API key is not configured.",
                secrets=self._secrets,
            )
        if not self.breaker.allow_request():
            raise ProviderError(
                provider=self.provider_name,
                code="circuit_open",
                message="groq circuit breaker is open.",
                retryable=True,
                secrets=self._secrets,
            )
        if not self.budget.consume():
            raise ProviderError(
                provider=self.provider_name,
                code="budget_exceeded",
                message="groq request budget exceeded.",
                secrets=self._secrets,
            )

        chosen = model or self.settings.GROQ_MODEL_REASONING
        client = self._get_client()
        async with self._semaphore:
            try:
                async with client.stream(
                    "POST",
                    "/chat/completions",
                    headers=self._auth_headers(),
                    json={
                        "model": chosen,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "stream": True,
                    },
                ) as resp:
                    if resp.status_code == 429:
                        self.breaker.record_failure()
                        raise ProviderError(
                            provider=self.provider_name,
                            code="rate_limited",
                            status_code=429,
                            message="Rate limited during streaming.",
                            secrets=self._secrets,
                        )
                    if resp.status_code >= 500:
                        self.breaker.record_failure()
                        raise ProviderError(
                            provider=self.provider_name,
                            code="http_error",
                            status_code=resp.status_code,
                            message=f"Upstream server error {resp.status_code} during streaming.",
                            secrets=self._secrets,
                        )
                    if resp.status_code >= 400:
                        raise ProviderError(
                            provider=self.provider_name,
                            code="http_error",
                            status_code=resp.status_code,
                            message=f"HTTP {resp.status_code} during streaming.",
                            secrets=self._secrets,
                        )
                    self.breaker.record_success()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        chunk = line[6:].strip()
                        if chunk == "[DONE]":
                            break
                        try:
                            obj = json.loads(chunk)
                        except json.JSONDecodeError:
                            continue
                        delta = ((obj.get("choices") or [{}])[0].get("delta") or {}).get("content")
                        if isinstance(delta, str) and delta:
                            yield delta
            except httpx.TimeoutException as exc:
                self.breaker.record_failure()
                raise ProviderError(
                    provider=self.provider_name,
                    code="timeout",
                    message=f"Streaming request timed out: {exc}",
                    secrets=self._secrets,
                ) from exc

    async def structured(
        self,
        messages: list[dict[str, Any]],
        schema_model: type[SchemaT],
        *,
        model: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> ProviderResult[SchemaT]:
        """Request structured JSON matching schema_model (strict json_schema or json_object + Pydantic)."""
        chosen = model or self.settings.GROQ_MODEL_FAST
        use_strict_schema = chosen in STRICT_JSON_SCHEMA_MODELS

        if use_strict_schema:
            strict_schema = _enforce_strict_schema(schema_model.model_json_schema())
            response_format: dict[str, Any] = {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_model.__name__,
                    "strict": True,
                    "schema": strict_schema,
                },
            }
            req_messages = messages
        else:
            response_format = {"type": "json_object"}
            schema_hint = json.dumps(schema_model.model_json_schema())
            req_messages = [
                {"role": "system", "content": f"Respond with a JSON object matching schema: {schema_hint}"},
                *messages,
            ]

        payload, latency_ms = await self.request_json(
            "POST",
            "/chat/completions",
            idempotent=False,
            headers=self._headers(),
            json_body={
                "model": chosen,
                "messages": req_messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": response_format,
            },
        )
        choices = payload.get("choices") or []
        content = ((choices[0] if choices else {}).get("message") or {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Empty structured output from Groq.",
                secrets=self._secrets,
            )
        try:
            parsed = schema_model.model_validate_json(content)
        except ValidationError as exc:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message=f"Structured output failed schema validation: {exc}",
                secrets=self._secrets,
            ) from exc

        return ProviderResult(
            provider=self.provider_name,
            data=parsed,
            latency_ms=latency_ms,
            metadata={"mode": "json_schema" if use_strict_schema else "json_object", "model": chosen},
        )

    async def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools_registry: dict[str, AllowedTool],
        *,
        model: str | None = None,
        max_rounds: int = 3,
        max_tokens: int = 1500,
    ) -> ProviderResult[ChatCompletionData]:
        """Run tool-calling strictly limited to allow-listed read-only tools with Pydantic validation."""
        for name, spec in tools_registry.items():
            if not spec.read_only or spec.name != name:
                raise ProviderError(
                    provider=self.provider_name,
                    code="validation_error",
                    message=f"Tool {name!r} must be read_only=True and match registry key.",
                    secrets=self._secrets,
                )

        chosen = model or self.settings.GROQ_MODEL_FAST
        tool_defs = [
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.args_schema.model_json_schema(),
                },
            }
            for spec in tools_registry.values()
        ]
        history = list(messages)
        tool_records: list[dict[str, Any]] = []
        total_latency = 0.0

        for _ in range(max(1, max_rounds)):
            payload, latency_ms = await self.request_json(
                "POST",
                "/chat/completions",
                idempotent=False,
                headers=self._headers(),
                json_body={
                    "model": chosen,
                    "messages": history,
                    "tools": tool_defs,
                    "tool_choice": "auto",
                    "max_tokens": max_tokens,
                    "temperature": 0.1,
                },
            )
            total_latency += latency_ms
            choices = payload.get("choices") or []
            if not choices:
                raise ProviderError(
                    provider=self.provider_name,
                    code="invalid_response",
                    message="Groq tool-calling response missing choices.",
                    secrets=self._secrets,
                )
            choice = choices[0]
            msg = choice.get("message") or {}
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                content = msg.get("content") or ""
                return ProviderResult(
                    provider=self.provider_name,
                    data=ChatCompletionData(
                        model=str(payload.get("model", chosen)),
                        content=str(content),
                        finish_reason=choice.get("finish_reason"),
                        usage=payload.get("usage") or {},
                        tool_records=tool_records,
                    ),
                    latency_ms=round(total_latency, 2),
                )

            history.append(msg)
            for tc in tool_calls:
                fn_block = tc.get("function") or {}
                fn_name = str(fn_block.get("name", ""))
                if fn_name not in tools_registry:
                    raise ProviderError(
                        provider=self.provider_name,
                        code="validation_error",
                        message=f"Disallowed tool call requested by model: {fn_name!r}.",
                        secrets=self._secrets,
                    )
                tool_spec = tools_registry[fn_name]
                if not tool_spec.read_only:
                    raise ProviderError(
                        provider=self.provider_name,
                        code="validation_error",
                        message=f"Non-read-only tool {fn_name!r} rejected.",
                        secrets=self._secrets,
                    )
                raw_args = fn_block.get("arguments") or "{}"
                try:
                    parsed_args = tool_spec.args_schema.model_validate_json(str(raw_args))
                except ValidationError as exc:
                    raise ProviderError(
                        provider=self.provider_name,
                        code="validation_error",
                        message=f"Invalid arguments for tool {fn_name!r}: {exc}",
                        secrets=self._secrets,
                    ) from exc

                tool_output = tool_spec.fn(parsed_args)
                if inspect.isawaitable(tool_output):
                    tool_output = await tool_output
                tool_records.append(
                    {
                        "tool": fn_name,
                        "args": parsed_args.model_dump(mode="json"),
                        "output": tool_output,
                    }
                )
                history.append(
                    {
                        "role": "tool",
                        "tool_call_id": str(tc.get("id", fn_name)),
                        "content": json.dumps(tool_output, default=str),
                    }
                )

        raise ProviderError(
            provider=self.provider_name,
            code="invalid_response",
            message="Exceeded maximum tool-calling rounds without final assistant response.",
            secrets=self._secrets,
        )

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.wav",
        language: str | None = None,
        model: str | None = None,
    ) -> ProviderResult[TranscriptData]:
        """Transcribe audio using GROQ_MODEL_STT (whisper-large-v3-turbo)."""
        chosen = model or self.settings.GROQ_MODEL_STT
        form_data: dict[str, Any] = {"model": chosen, "response_format": "json"}
        if language:
            form_data["language"] = language

        payload, latency_ms = await self.request_json(
            "POST",
            "/audio/transcriptions",
            idempotent=False,
            headers=self._headers(),
            data=form_data,
            files={"file": (filename, audio_bytes, "audio/wav")},
        )
        text = payload.get("text")
        if not isinstance(text, str):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Groq audio transcription response missing 'text'.",
                secrets=self._secrets,
            )
        return ProviderResult(
            provider=self.provider_name,
            data=TranscriptData(text=text, language=payload.get("language") or language),
            latency_ms=latency_ms,
        )

    async def _probe(self) -> ProbeResult:
        if not self.configured:
            return ProbeResult(
                provider=self.provider_name,
                configured=False,
                ok=False,
                status="unconfigured",
                detail="GROQ_API_KEY not set",
            )
        start = time.monotonic()
        try:
            missing = await self.validate_models()
            latency = round((time.monotonic() - start) * 1000.0, 2)
            if missing:
                return ProbeResult(
                    provider=self.provider_name,
                    configured=True,
                    ok=False,
                    status="degraded",
                    latency_ms=latency,
                    detail=f"Missing configured model IDs: {', '.join(missing)}",
                    warnings=[f"Missing Groq model: {m}" for m in missing],
                )
            return ProbeResult(
                provider=self.provider_name,
                configured=True,
                ok=True,
                status="ok",
                latency_ms=latency,
                detail=f"{len(self.available_models)} models available; all configured models verified",
            )
        except ProviderError as exc:
            latency = round((time.monotonic() - start) * 1000.0, 2)
            return ProbeResult(
                provider=self.provider_name,
                configured=True,
                ok=False,
                status="unavailable",
                latency_ms=latency,
                detail=exc.message,
            )
