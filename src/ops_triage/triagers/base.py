"""The interface every triager implements."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..models import Request, TriageResult


class TriageError(RuntimeError):
    """A triager could not produce a valid result."""


@runtime_checkable
class Triager(Protocol):
    name: str

    def triage(self, request: Request) -> TriageResult:  # pragma: no cover - protocol
        ...
