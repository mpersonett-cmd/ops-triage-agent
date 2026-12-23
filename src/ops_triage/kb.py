"""Load the Markdown knowledge base (YAML front matter + body)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .models import CATEGORIES

_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", re.DOTALL)
DEFAULT_KB_DIR = "kb"


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    category: str
    body: str
    tags: tuple[str, ...] = field(default=())
    path: str = ""

    @property
    def search_text(self) -> str:
        # Title and tags are repeated so they weigh more than body text in BM25.
        tags = " ".join(self.tags)
        return f"{self.title} {self.title} {tags} {tags} {self.body}"

    def render(self) -> str:
        """The form used when injecting an article into a prompt."""
        tags = ", ".join(self.tags)
        return (
            f'<article id="{self.id}" category="{self.category}" tags="{tags}">\n'
            f"# {self.title}\n\n{self.body.strip()}\n</article>"
        )


class KBError(ValueError):
    pass


def parse_article(text: str, path: str = "<memory>") -> Article:
    match = _FRONT_MATTER.match(text)
    if not match:
        raise KBError(f"{path}: missing YAML front matter")
    meta = yaml.safe_load(match.group(1)) or {}
    for key in ("id", "title", "category"):
        if not meta.get(key):
            raise KBError(f"{path}: front matter is missing '{key}'")
    if meta["category"] not in CATEGORIES:
        raise KBError(f"{path}: unknown category {meta['category']!r}")
    return Article(
        id=str(meta["id"]),
        title=str(meta["title"]),
        category=str(meta["category"]),
        tags=tuple(str(t) for t in meta.get("tags") or ()),
        body=match.group(2).strip(),
        path=path,
    )


def resolve_kb_dir(kb_dir: str | os.PathLike[str] | None = None) -> Path:
    return Path(kb_dir or os.environ.get("TRIAGE_KB_DIR") or DEFAULT_KB_DIR)


def load_kb(kb_dir: str | os.PathLike[str] | None = None) -> list[Article]:
    """Load every ``*.md`` article in ``kb_dir``, sorted by ID (stable prompt order)."""
    directory = resolve_kb_dir(kb_dir)
    if not directory.is_dir():
        raise KBError(f"knowledge base directory not found: {directory}")
    articles = [
        parse_article(p.read_text(encoding="utf-8"), str(p))
        for p in sorted(directory.glob("*.md"))
        if p.name.lower() != "readme.md"
    ]
    if not articles:
        raise KBError(f"no articles found in {directory}")
    ids = [a.id for a in articles]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise KBError(f"duplicate article ids: {sorted(duplicates)}")
    return sorted(articles, key=lambda a: a.id)
