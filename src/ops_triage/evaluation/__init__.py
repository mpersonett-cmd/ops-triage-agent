"""Evaluation harness: dataset loading, metrics, optional judge and scorecards."""

from .metrics import accuracy, citation_hit_rate, confusion_matrix, macro_f1, per_class
from .runner import EvalRun, Example, load_dataset, run_eval

__all__ = [
    "EvalRun",
    "Example",
    "accuracy",
    "citation_hit_rate",
    "confusion_matrix",
    "load_dataset",
    "macro_f1",
    "per_class",
    "run_eval",
]
