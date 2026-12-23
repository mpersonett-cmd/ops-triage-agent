"""Claude-backed triager: redact -> retrieve -> one structured-output call -> guardrails."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from ..guardrails import CommandAllowlist, apply_guardrails
from ..kb import Article
from ..models import CATEGORIES, LABELS, Category, Label, Request, TriageResult, Usage
from ..redact import redact
from ..retrieval import BM25
from .base import TriageError
from .prompts import OUTPUT_SCHEMA, build_system, build_user_message, request_to_text

log = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_EFFORT = "low"  # classification + a short draft; raise it if the eval says so
DEFAULT_MAX_TOKENS = 8000  # adaptive thinking shares this budget with the JSON answer
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class MalformedOutput(ValueError):
    """The model's answer did not match the expected schema."""


@dataclass(frozen=True)
class LLMConfig:
    model: str = DEFAULT_MODEL
    effort: str = DEFAULT_EFFORT
    max_tokens: int = DEFAULT_MAX_TOKENS
    top_k: int = 4
    max_attempts: int = 3  # attempts at getting schema-valid output (API retries are the SDK's)
    use_fallbacks: bool = True  # server-side refusal fallback (Claude API only)

    @classmethod
    def from_env(cls, **overrides: Any) -> LLMConfig:
        values: dict[str, Any] = {
            "model": os.environ.get("TRIAGE_MODEL", DEFAULT_MODEL),
            "effort": os.environ.get("TRIAGE_EFFORT", DEFAULT_EFFORT),
            "use_fallbacks": os.environ.get("TRIAGE_FALLBACKS", "1") not in ("0", "false"),
        }
        values.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**values)


def make_client() -> Any:
    """Create the Anthropic client lazily so the package works without the extra."""
    try:
        import anthropic
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise TriageError(
            "the 'llm' triager needs the anthropic SDK: pip install 'ops-triage-agent[llm]'"
        ) from exc
    # Credentials resolve from ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic()


def parse_output(text: str, known_ids: set[str]) -> tuple[dict[str, Any], list[str]]:
    """Validate the model's JSON. Returns (fields, flags); raises MalformedOutput."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MalformedOutput(f"not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise MalformedOutput("top-level JSON value is not an object")
    missing = [k for k in OUTPUT_SCHEMA["required"] if k not in data]
    if missing:
        raise MalformedOutput(f"missing fields: {missing}")
    if data["label"] not in LABELS:
        raise MalformedOutput(f"unknown label {data['label']!r}")
    if data["category"] not in CATEGORIES:
        raise MalformedOutput(f"unknown category {data['category']!r}")
    if not isinstance(data["draft_reply"], str) or not data["draft_reply"].strip():
        raise MalformedOutput("draft_reply is empty")
    try:
        data["confidence"] = float(data["confidence"])
    except (TypeError, ValueError) as exc:
        raise MalformedOutput("confidence is not a number") from exc
    cited = data["cited_articles"]
    if not isinstance(cited, list) or not all(isinstance(c, str) for c in cited):
        raise MalformedOutput("cited_articles is not a list of strings")
    flags: list[str] = []
    unknown = [c for c in cited if c not in known_ids]
    if unknown:
        flags.append("guardrail:unknown_citation_dropped")
        data["cited_articles"] = [c for c in cited if c in known_ids]
    return data, flags


def _usage_from(response: Any) -> Usage:
    usage = getattr(response, "usage", None)

    def field(name: str) -> int:
        value = getattr(usage, name, 0)
        return value if isinstance(value, int) else 0

    return Usage(
        input_tokens=field("input_tokens"),
        output_tokens=field("output_tokens"),
        cache_read_input_tokens=field("cache_read_input_tokens"),
        cache_creation_input_tokens=field("cache_creation_input_tokens"),
    )


def _response_text(response: Any) -> str:
    texts = [b.text for b in getattr(response, "content", []) if getattr(b, "type", "") == "text"]
    if not texts:
        raise MalformedOutput("response has no text block")
    # With server-side fallback the final model's answer is the last text block.
    return texts[-1]


class LLMTriager:
    name = "llm"

    def __init__(
        self,
        articles: Sequence[Article],
        config: LLMConfig | None = None,
        client: Any | None = None,
    ) -> None:
        self.articles = list(articles)
        self.known_ids = {a.id for a in self.articles}
        self.config = config or LLMConfig.from_env()
        self.index = BM25(self.articles)
        self.allowlist = CommandAllowlist.from_articles(self.articles)
        self.system = build_system(self.articles)
        self._client = client

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = make_client()
        return self._client

    def build_request(self, request: Request) -> tuple[dict[str, Any], list[str]]:
        """Assemble API kwargs. Redaction happens here, before anything leaves the process."""
        redaction = redact(request_to_text(request))
        hits = self.index.search(redaction.text, k=self.config.top_k)
        notes = []
        if redaction.has_secrets:
            notes.append("a secret-like value was detected in the request and redacted")
        kwargs: dict[str, Any] = {
            "model": self.config.model,
            "max_tokens": self.config.max_tokens,
            "system": self.system,
            "messages": [
                {"role": "user", "content": build_user_message(redaction.text, hits, notes)}
            ],
            "output_config": {
                "effort": self.config.effort,
                "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
            },
        }
        if self.config.use_fallbacks:
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"
        return kwargs, redaction.flags

    def _call(self, kwargs: dict[str, Any]) -> Any:
        import anthropic

        create = (
            self.client.beta.messages.create
            if self.config.use_fallbacks
            else self.client.messages.create
        )
        try:
            return create(**kwargs)
        except anthropic.AuthenticationError as exc:
            raise TriageError(
                "authentication failed: run `ant auth login` or set ANTHROPIC_API_KEY"
            ) from exc
        except anthropic.NotFoundError as exc:
            raise TriageError(f"model not found: {kwargs['model']}") from exc
        except anthropic.BadRequestError as exc:
            raise TriageError(f"bad request: {exc.message}") from exc
        except anthropic.RateLimitError as exc:
            raise TriageError("rate limited after SDK retries; try again later") from exc
        except anthropic.APIStatusError as exc:
            raise TriageError(f"API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise TriageError("could not reach the Anthropic API") from exc

    def triage(self, request: Request) -> TriageResult:
        kwargs, flags = self.build_request(request)
        usage = Usage()
        last_error: Exception | None = None
        for attempt in range(1, self.config.max_attempts + 1):
            response = self._call(kwargs)
            usage.add(_usage_from(response))
            stop = getattr(response, "stop_reason", None)
            if stop == "refusal":
                # Not retried: the same input would be declined again.
                raise TriageError("the model declined this request (stop_reason=refusal)")
            try:
                if stop == "max_tokens":
                    raise MalformedOutput("output truncated at max_tokens")
                data, parse_flags = parse_output(_response_text(response), self.known_ids)
            except MalformedOutput as exc:
                last_error = exc
                log.warning("attempt %d: malformed output: %s", attempt, exc)
                continue
            guarded = apply_guardrails(data["draft_reply"], self.allowlist)
            if attempt > 1:
                parse_flags.append(f"retried:{attempt - 1}")
            return TriageResult(
                label=Label(data["label"]),
                category=Category(data["category"]),
                confidence=data["confidence"],
                draft_reply=guarded.text,
                cited_articles=data["cited_articles"],
                reasoning_summary=data["reasoning_summary"],
                flags=sorted(set(flags + parse_flags + guarded.flags)),
                usage=usage,
            )
        raise TriageError(
            f"no valid output after {self.config.max_attempts} attempts: {last_error}"
        )
