"""Core data types shared by every triager and the eval harness."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class Label(StrEnum):
    """What the support engineer should do with the request."""

    ANSWER = "answer"  # the KB covers it; reply with steps
    CLARIFY = "clarify"  # in scope, but we need more information first
    REDIRECT = "redirect"  # not a platform-team request; point to the right place
    ESCALATE = "escalate"  # outage-like, security-sensitive, or needs a human now


class Category(StrEnum):
    ACCESS = "access"
    CI = "ci"
    KUBERNETES = "kubernetes"
    TERRAFORM = "terraform"
    NETWORKING = "networking"
    DATABASE = "database"
    OBSERVABILITY = "observability"
    OTHER = "other"


LABELS: tuple[str, ...] = tuple(label.value for label in Label)
CATEGORIES: tuple[str, ...] = tuple(category.value for category in Category)


@dataclass(frozen=True)
class Request:
    """An incoming support request."""

    title: str
    body: str
    links: tuple[str, ...] = ()
    id: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Request:
        if "title" not in data or "body" not in data:
            raise ValueError("a request needs 'title' and 'body' fields")
        return cls(
            title=str(data["title"]),
            body=str(data["body"]),
            links=tuple(str(link) for link in data.get("links") or ()),
            id=str(data["id"]) if data.get("id") is not None else None,
        )

    @property
    def text(self) -> str:
        parts = [self.title, self.body, *self.links]
        return "\n".join(part for part in parts if part)


@dataclass
class Usage:
    """Token accounting for one triage call (zero for the baseline)."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0

    def add(self, other: Usage) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_input_tokens += other.cache_read_input_tokens
        self.cache_creation_input_tokens += other.cache_creation_input_tokens


@dataclass
class TriageResult:
    """Structured output of a triager."""

    label: Label
    category: Category
    confidence: float
    draft_reply: str
    cited_articles: list[str] = field(default_factory=list)
    reasoning_summary: str = ""
    flags: list[str] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)

    def __post_init__(self) -> None:
        self.label = Label(self.label)
        self.category = Category(self.category)
        self.confidence = max(0.0, min(1.0, float(self.confidence)))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["label"] = self.label.value
        data["category"] = self.category.value
        data["confidence"] = round(self.confidence, 3)
        return data
