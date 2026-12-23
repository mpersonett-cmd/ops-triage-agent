from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ops_triage.kb import load_kb

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def articles():
    return load_kb(ROOT / "kb")


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


def make_response(
    payload: dict[str, Any] | str | None,
    stop_reason: str = "end_turn",
    usage: dict[str, int] | None = None,
) -> SimpleNamespace:
    """Build an object shaped like an anthropic Message, enough for the triager."""
    content = []
    if payload is not None:
        text = payload if isinstance(payload, str) else json.dumps(payload)
        content = [
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ]
    usage = usage or {"input_tokens": 120, "output_tokens": 80, "cache_read_input_tokens": 3000}
    return SimpleNamespace(content=content, stop_reason=stop_reason, usage=SimpleNamespace(**usage))


class FakeMessages:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeClient:
    """Stands in for anthropic.Anthropic; both endpoints share one response queue."""

    def __init__(self, responses: list[Any]) -> None:
        self.messages = FakeMessages(responses)
        self.beta = SimpleNamespace(messages=self.messages)

    @property
    def calls(self) -> list[dict[str, Any]]:
        return self.messages.calls


def valid_payload(**overrides: Any) -> dict[str, Any]:
    payload = {
        "label": "answer",
        "category": "terraform",
        "confidence": 0.82,
        "draft_reply": "Add a `moved` block, then run `terraform plan` and confirm no destroys.",
        "cited_articles": ["KB-012"],
        "reasoning_summary": "Rename without a moved block.",
    }
    payload.update(overrides)
    return payload
