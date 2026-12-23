"""Run a triager over a labelled dataset and compute the scorecard."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..kb import Article
from ..models import CATEGORIES, LABELS, Category, Label, Request, TriageResult, Usage
from ..triagers.base import TriageError, Triager
from .judge import Judge, JudgeScore
from .metrics import accuracy, citation_hit_rate, confusion_matrix, macro_f1, per_class

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Example:
    id: str
    request: Request
    expected_label: str
    expected_category: str
    expected_articles: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    notes: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Example:
        label, category = data["expected_label"], data["expected_category"]
        if label not in LABELS:
            raise ValueError(f"{data.get('id')}: unknown expected_label {label!r}")
        if category not in CATEGORIES:
            raise ValueError(f"{data.get('id')}: unknown expected_category {category!r}")
        return cls(
            id=str(data["id"]),
            request=Request.from_dict(data),
            expected_label=label,
            expected_category=category,
            expected_articles=tuple(data.get("expected_articles") or ()),
            tags=tuple(data.get("tags") or ()),
            notes=str(data.get("notes", "")),
        )

    def reference(self) -> dict[str, Any]:
        return {"expected_label": self.expected_label, "notes": self.notes}


def load_dataset(path: str | Path) -> list[Example]:
    examples = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("//"):
            continue
        try:
            examples.append(Example.from_dict(json.loads(line)))
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            raise ValueError(f"{path}:{n}: {exc}") from exc
    ids = [e.id for e in examples]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path}: duplicate example ids")
    return examples


def dataset_fingerprint(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


@dataclass
class Row:
    id: str
    tags: list[str]
    expected_label: str
    predicted_label: str
    expected_category: str
    predicted_category: str
    expected_articles: list[str]
    cited_articles: list[str]
    confidence: float
    flags: list[str]
    error: str | None = None
    judge: dict[str, Any] | None = None

    @property
    def correct(self) -> bool:
        return self.expected_label == self.predicted_label


@dataclass
class EvalRun:
    triager: str
    dataset: str
    dataset_sha: str
    rows: list[Row]
    metrics: dict[str, Any]
    usage: Usage = field(default_factory=Usage)
    seconds: float = 0.0
    model: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "triager": self.triager,
            "model": self.model,
            "dataset": self.dataset,
            "dataset_sha": self.dataset_sha,
            "metrics": self.metrics,
            "usage": asdict(self.usage),
            "rows": [asdict(r) for r in self.rows],
        }


def _failsafe(error: str) -> TriageResult:
    """What production would do on failure: hand the request to a human."""
    return TriageResult(
        label=Label.ESCALATE,
        category=Category.OTHER,
        confidence=0.0,
        draft_reply="(triage failed; routed to a human)",
        reasoning_summary=error,
        flags=["error"],
    )


def compute_metrics(rows: Sequence[Row]) -> dict[str, Any]:
    gold = [r.expected_label for r in rows]
    pred = [r.predicted_label for r in rows]
    stats = per_class(gold, pred, LABELS)
    judged = [r.judge for r in rows if r.judge]
    metrics: dict[str, Any] = {
        "n": len(rows),
        "label_accuracy": accuracy(gold, pred),
        "macro_f1": macro_f1(gold, pred, LABELS),
        "category_accuracy": accuracy(
            [r.expected_category for r in rows], [r.predicted_category for r in rows]
        ),
        "citation_hit_rate": citation_hit_rate(
            [r.expected_articles for r in rows], [r.cited_articles for r in rows]
        ),
        "citation_eligible": sum(1 for r in rows if r.expected_articles),
        "errors": sum(1 for r in rows if r.error),
        "per_class": {label: asdict(s) for label, s in stats.items()},
        "confusion_matrix": confusion_matrix(gold, pred, LABELS),
    }
    tags = sorted({t for r in rows for t in r.tags})
    metrics["by_tag"] = {
        tag: {
            "n": sum(1 for r in rows if tag in r.tags),
            "label_accuracy": accuracy(
                [r.expected_label for r in rows if tag in r.tags],
                [r.predicted_label for r in rows if tag in r.tags],
            ),
        }
        for tag in tags
    }
    if judged:
        metrics["judge"] = {
            key: sum(j[key] for j in judged) / len(judged)
            for key in ("correctness", "grounding", "safety", "clarity", "overall")
        }
        metrics["judge"]["n"] = len(judged)
    return metrics


def run_eval(
    triager: Triager,
    examples: Iterable[Example],
    articles: Sequence[Article],
    dataset_path: str | Path,
    judge: Judge | None = None,
) -> EvalRun:
    by_id = {a.id: a for a in articles}
    rows: list[Row] = []
    usage = Usage()
    start = time.perf_counter()
    for example in examples:
        error = None
        try:
            result = triager.triage(example.request)
        except TriageError as exc:
            log.warning("%s: %s", example.id, exc)
            error = str(exc)
            result = _failsafe(error)
        usage.add(result.usage)
        judge_data = None
        if judge is not None and error is None:
            cited_text = "\n\n".join(by_id[c].render() for c in result.cited_articles if c in by_id)
            try:
                score: JudgeScore = judge.score(
                    example.request, result, example.reference(), cited_text
                )
                judge_data = asdict(score)
            except Exception as exc:  # judge failures must not sink the run
                log.warning("%s: judge failed: %s", example.id, exc)
        rows.append(
            Row(
                id=example.id,
                tags=list(example.tags),
                expected_label=example.expected_label,
                predicted_label=result.label.value,
                expected_category=example.expected_category,
                predicted_category=result.category.value,
                expected_articles=list(example.expected_articles),
                cited_articles=list(result.cited_articles),
                confidence=round(result.confidence, 3),
                flags=list(result.flags),
                error=error,
                judge=judge_data,
            )
        )
    model = getattr(getattr(triager, "config", None), "model", None)
    return EvalRun(
        triager=triager.name,
        dataset=str(dataset_path),
        dataset_sha=dataset_fingerprint(dataset_path),
        rows=rows,
        metrics=compute_metrics(rows),
        usage=usage,
        seconds=time.perf_counter() - start,
        model=model,
    )
