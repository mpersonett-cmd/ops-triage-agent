"""Classification metrics, written out by hand so the math is easy to audit."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ClassStats:
    precision: float
    recall: float
    f1: float
    support: int  # number of gold examples with this label


def confusion_matrix(
    gold: Sequence[str], pred: Sequence[str], labels: Sequence[str]
) -> dict[str, dict[str, int]]:
    """``matrix[g][p]`` = number of examples with gold label g predicted as p."""
    if len(gold) != len(pred):
        raise ValueError("gold and pred must have the same length")
    matrix = {g: dict.fromkeys(labels, 0) for g in labels}
    for g, p in zip(gold, pred, strict=True):
        if g not in matrix or p not in matrix[g]:
            raise ValueError(f"label outside the label set: {g!r} -> {p!r}")
        matrix[g][p] += 1
    return matrix


def _safe_div(num: float, den: float) -> float:
    return num / den if den else 0.0


def per_class(
    gold: Sequence[str], pred: Sequence[str], labels: Sequence[str]
) -> dict[str, ClassStats]:
    matrix = confusion_matrix(gold, pred, labels)
    stats = {}
    for label in labels:
        tp = matrix[label][label]
        predicted = sum(matrix[g][label] for g in labels)
        actual = sum(matrix[label].values())
        precision = _safe_div(tp, predicted)
        recall = _safe_div(tp, actual)
        f1 = _safe_div(2 * precision * recall, precision + recall)
        stats[label] = ClassStats(precision, recall, f1, actual)
    return stats


def accuracy(gold: Sequence[str], pred: Sequence[str]) -> float:
    if len(gold) != len(pred):
        raise ValueError("gold and pred must have the same length")
    return _safe_div(sum(g == p for g, p in zip(gold, pred, strict=True)), len(gold))


def macro_f1(gold: Sequence[str], pred: Sequence[str], labels: Sequence[str]) -> float:
    """Unweighted mean F1 over labels that occur in gold or pred.

    Labels that never occur in either are skipped instead of counted as 0, so
    a small dataset that lacks a class is not penalised for it.
    """
    stats = per_class(gold, pred, labels)
    present = [label for label in labels if label in set(gold) | set(pred)]
    return _safe_div(sum(stats[label].f1 for label in present), len(present))


def citation_hit_rate(expected: Sequence[Sequence[str]], cited: Sequence[Sequence[str]]) -> float:
    """Share of examples with expected articles where at least one was cited.

    Examples with no expected articles (e.g. most ``clarify`` cases) are excluded.
    """
    pairs = [(set(e), set(c)) for e, c in zip(expected, cited, strict=True) if e]
    return _safe_div(sum(1 for e, c in pairs if e & c), len(pairs))
