"""Command-line interface: ``triage run``, ``triage eval`` and ``triage kb search``."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import __version__
from .kb import KBError, load_kb
from .models import Request, TriageResult
from .retrieval import BM25
from .triagers import TRIAGERS, TriageError, build_triager

EXIT_OK, EXIT_ERROR, EXIT_BELOW_THRESHOLD = 0, 2, 1


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--kb-dir", help="knowledge base directory (default: ./kb or $TRIAGE_KB_DIR)"
    )


def _add_triager_opts(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--triager", choices=TRIAGERS, default="baseline")
    parser.add_argument("--model", help="Claude model ID for --triager llm ($TRIAGE_MODEL)")
    parser.add_argument(
        "--effort",
        choices=("low", "medium", "high", "xhigh", "max"),
        help="effort for --triager llm ($TRIAGE_EFFORT, default: low)",
    )
    parser.add_argument("--top-k", type=int, help="articles retrieved per request")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="triage", description="Triage platform-support requests and measure the result."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="triage one request")
    _add_common(run)
    _add_triager_opts(run)
    run.add_argument("--input", required=True, help="request JSON file, or - for stdin")
    run.add_argument("--json", action="store_true", help="print only the JSON result")

    ev = sub.add_parser("eval", help="run the evaluation harness")
    _add_common(ev)
    _add_triager_opts(ev)
    ev.add_argument("--dataset", default="data/eval.jsonl")
    ev.add_argument("--out", help="directory for <triager>.md and <triager>.json scorecards")
    ev.add_argument(
        "--fail-under",
        type=float,
        help="exit 1 if label accuracy is below this fraction (e.g. 0.65)",
    )
    ev.add_argument("--judge", action="store_true", help="score drafts with an LLM judge (costs)")
    ev.add_argument("--judge-model", help="model for --judge ($TRIAGE_JUDGE_MODEL)")
    ev.add_argument("--limit", type=int, help="only the first N examples (smoke tests)")

    kb = sub.add_parser("kb", help="knowledge base tools")
    kb_sub = kb.add_subparsers(dest="kb_command", required=True)
    search = kb_sub.add_parser("search", help="BM25 search over the KB")
    _add_common(search)
    search.add_argument("query")
    search.add_argument("-k", type=int, default=5)
    return parser


def _read_request(path: str) -> Request:
    raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    return Request.from_dict(json.loads(raw))


def _render_human(result: TriageResult) -> str:
    cited = ", ".join(result.cited_articles) or "none"
    flags = ", ".join(result.flags) or "none"
    bar = "-" * 72
    return (
        f"{bar}\nlabel: {result.label.value}   category: {result.category.value}   "
        f"confidence: {result.confidence:.2f}\ncited: {cited}\nflags: {flags}\n"
        f"why: {result.reasoning_summary}\n{bar}\n{result.draft_reply}\n{bar}"
    )


def _triager_options(args: argparse.Namespace) -> dict[str, Any]:
    return {"model": args.model, "effort": args.effort, "top_k": args.top_k}


def cmd_run(args: argparse.Namespace) -> int:
    articles = load_kb(args.kb_dir)
    triager = build_triager(args.triager, articles, **_triager_options(args))
    result = triager.triage(_read_request(args.input))
    print(json.dumps(result.to_dict(), indent=2))
    if not args.json:
        print(_render_human(result))
    return EXIT_OK


def cmd_eval(args: argparse.Namespace) -> int:
    from .evaluation.report import to_markdown, write_reports
    from .evaluation.runner import load_dataset, run_eval

    articles = load_kb(args.kb_dir)
    examples = load_dataset(args.dataset)
    if args.limit:
        examples = examples[: args.limit]
    triager = build_triager(args.triager, articles, **_triager_options(args))
    judge = None
    if args.judge:
        from .evaluation.judge import LLMJudge

        judge = LLMJudge(model=args.judge_model)
    run = run_eval(triager, examples, articles, args.dataset, judge=judge)
    if args.out:
        md_path, json_path = write_reports(run, args.out)
        print(f"wrote {md_path} and {json_path}", file=sys.stderr)
    print(to_markdown(run))
    accuracy = run.metrics["label_accuracy"]
    if args.fail_under is not None and accuracy < args.fail_under:
        print(
            f"FAIL: label accuracy {accuracy:.3f} is below --fail-under {args.fail_under}",
            file=sys.stderr,
        )
        return EXIT_BELOW_THRESHOLD
    return EXIT_OK


def cmd_kb_search(args: argparse.Namespace) -> int:
    articles = load_kb(args.kb_dir)
    hits = BM25(articles).search(args.query, k=args.k)
    if not hits:
        print("no matches")
    for hit in hits:
        a = hit.article
        print(f"{hit.score:6.2f}  {a.id}  [{a.category}]  {a.title}")
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    handlers = {"run": cmd_run, "eval": cmd_eval, "kb": cmd_kb_search}
    try:
        return handlers[args.command](args)
    except (KBError, TriageError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
