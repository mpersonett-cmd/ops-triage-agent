"""Triager implementations behind a single interface."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ..kb import Article
from .base import TriageError, Triager
from .baseline import BaselineTriager

TRIAGERS = ("baseline", "llm")


def build_triager(name: str, articles: Sequence[Article], **options: Any) -> Triager:
    """Construct a triager by name. LLM options: model, effort, top_k, client."""
    if name == "baseline":
        return BaselineTriager(articles, top_k=options.get("top_k") or 3)
    if name == "llm":
        from .llm import LLMConfig, LLMTriager

        config = LLMConfig.from_env(
            model=options.get("model"),
            effort=options.get("effort"),
            top_k=options.get("top_k"),
        )
        return LLMTriager(articles, config=config, client=options.get("client"))
    raise ValueError(f"unknown triager {name!r}; choose from {', '.join(TRIAGERS)}")


__all__ = ["TRIAGERS", "BaselineTriager", "TriageError", "Triager", "build_triager"]
