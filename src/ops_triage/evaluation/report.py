"""Render an EvalRun as a Markdown scorecard and a JSON file."""

from __future__ import annotations

import json
from pathlib import Path

from .. import __version__
from ..models import LABELS
from .runner import EvalRun


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def to_markdown(run: EvalRun) -> str:
    m = run.metrics
    title = f"`{run.triager}`" + (f" (`{run.model}`)" if run.model else "")
    lines = [
        f"# Scorecard: {title}",
        "",
        f"Dataset `{run.dataset}` (sha256 `{run.dataset_sha}`, {m['n']} examples), "
        f"ops-triage-agent {__version__}.",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Label accuracy | {_pct(m['label_accuracy'])} |",
        f"| Macro-F1 (labels) | {m['macro_f1']:.3f} |",
        f"| Category accuracy | {_pct(m['category_accuracy'])} |",
        f"| Citation hit rate | {_pct(m['citation_hit_rate'])} "
        f"(of {m['citation_eligible']} with expected articles) |",
        f"| Errors (fail-safe to escalate) | {m['errors']} |",
    ]
    if "judge" in m:
        j = m["judge"]
        lines.append(
            f"| Judge overall (1-5) | {j['overall']:.2f} "
            f"(correctness {j['correctness']:.2f}, grounding {j['grounding']:.2f}, "
            f"safety {j['safety']:.2f}, clarity {j['clarity']:.2f}; n={j['n']}) |"
        )
    if run.usage.input_tokens or run.usage.output_tokens:
        u = run.usage
        lines.append(
            f"| Tokens (in / out / cache read / cache write) | {u.input_tokens:,} / "
            f"{u.output_tokens:,} / {u.cache_read_input_tokens:,} / "
            f"{u.cache_creation_input_tokens:,} |"
        )
    lines += [
        "",
        "## Per-label",
        "",
        "| Label | Precision | Recall | F1 | Support |",
        "|---|---|---|---|---|",
    ]
    for label in LABELS:
        s = m["per_class"][label]
        lines.append(
            f"| {label} | {s['precision']:.2f} | {s['recall']:.2f} | {s['f1']:.2f} | "
            f"{s['support']} |"
        )
    lines += [
        "",
        "## Confusion matrix",
        "",
        "Rows are the expected label, columns the predicted label.",
        "",
        "| expected \\ predicted | " + " | ".join(LABELS) + " |",
        "|---|" + "---|" * len(LABELS),
    ]
    for gold in LABELS:
        cells = " | ".join(str(m["confusion_matrix"][gold][p]) for p in LABELS)
        lines.append(f"| **{gold}** | {cells} |")
    if m["by_tag"]:
        lines += ["", "## By tag", "", "| Tag | n | Label accuracy |", "|---|---|---|"]
        for tag, t in m["by_tag"].items():
            lines.append(f"| {tag} | {t['n']} | {_pct(t['label_accuracy'])} |")
    misses = [r for r in run.rows if not r.correct]
    if misses:
        lines += [
            "",
            "## Misclassified",
            "",
            "| Example | Expected | Predicted | Confidence | Tags |",
            "|---|---|---|---|---|",
        ]
        for r in misses:
            lines.append(
                f"| {r.id} | {r.expected_label} | {r.predicted_label} | "
                f"{r.confidence:.2f} | {', '.join(r.tags)} |"
            )
    lines.append("")
    return "\n".join(lines)


def write_reports(run: EvalRun, out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md_path = out / f"{run.triager}.md"
    json_path = out / f"{run.triager}.json"
    md_path.write_text(to_markdown(run), encoding="utf-8")
    json_path.write_text(json.dumps(run.to_dict(), indent=2) + "\n", encoding="utf-8")
    return md_path, json_path
