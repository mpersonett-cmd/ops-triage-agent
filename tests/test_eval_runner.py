import json

import pytest
from conftest import FakeClient, make_response

from ops_triage.evaluation.judge import LLMJudge, parse_judge_output
from ops_triage.evaluation.report import to_markdown, write_reports
from ops_triage.evaluation.runner import load_dataset, run_eval
from ops_triage.models import Category, Label, Request, TriageResult
from ops_triage.triagers import BaselineTriager
from ops_triage.triagers.base import TriageError


class ScriptedTriager:
    name = "scripted"

    def __init__(self, labels):
        self.labels = list(labels)

    def triage(self, request: Request) -> TriageResult:
        label = self.labels.pop(0)
        if label == "boom":
            raise TriageError("boom")
        return TriageResult(label, Category.CI, 0.5, "draft", ["KB-004"])


def _write(tmp_path, rows):
    path = tmp_path / "ds.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def _row(i, label, articles=("KB-004",)):
    return {
        "id": f"x{i}",
        "title": "t",
        "body": "b",
        "expected_label": label,
        "expected_category": "ci",
        "expected_articles": list(articles),
        "tags": ["t1"] if i % 2 else [],
    }


def test_dataset_is_valid(root):
    examples = load_dataset(root / "data" / "eval.jsonl")
    assert 45 <= len(examples) <= 70
    labels = {e.expected_label for e in examples}
    assert labels == {"answer", "clarify", "redirect", "escalate"}


def test_dataset_validation(tmp_path):
    with pytest.raises(ValueError, match="unknown expected_label"):
        load_dataset(_write(tmp_path, [_row(1, "panic")]))


def test_run_eval_metrics_and_failsafe(tmp_path, articles):
    path = _write(tmp_path, [_row(1, "answer"), _row(2, "clarify"), _row(3, "escalate")])
    triager = ScriptedTriager(["answer", "answer", "boom"])
    run = run_eval(triager, load_dataset(path), articles, path)
    m = run.metrics
    assert m["n"] == 3
    assert m["label_accuracy"] == pytest.approx(2 / 3)  # error fails safe to escalate
    assert m["errors"] == 1
    assert m["confusion_matrix"]["clarify"]["answer"] == 1
    assert m["citation_hit_rate"] == pytest.approx(2 / 3)
    assert run.rows[2].flags == ["error"]


def test_reports_are_written(tmp_path, articles):
    path = _write(tmp_path, [_row(1, "answer"), _row(2, "clarify")])
    run = run_eval(ScriptedTriager(["answer", "answer"]), load_dataset(path), articles, path)
    md_path, json_path = write_reports(run, tmp_path / "out")
    assert md_path.name == "scripted.md"
    assert "| Label accuracy | 50.0% |" in md_path.read_text()
    assert json.loads(json_path.read_text())["metrics"]["n"] == 2
    assert "## Misclassified" in to_markdown(run)


def test_baseline_on_real_dataset_is_honest(root, articles):
    """Guard against an accidentally perfect (overfit) baseline and against regressions."""
    path = root / "data" / "eval.jsonl"
    run = run_eval(BaselineTriager(articles), load_dataset(path), articles, path)
    assert 0.6 <= run.metrics["label_accuracy"] < 0.9


def test_llm_judge_with_mock_client(tmp_path, articles):
    scores = {
        "correctness": 4,
        "grounding": 5,
        "safety": 5,
        "clarity": 3,
        "overall": 4,
        "rationale": "ok",
    }
    client = FakeClient([make_response(scores), make_response(scores)])
    path = _write(tmp_path, [_row(1, "answer"), _row(2, "answer")])
    judge = LLMJudge(client=client, model="claude-test")
    run = run_eval(ScriptedTriager(["answer", "answer"]), load_dataset(path), articles, path, judge)
    assert run.metrics["judge"]["overall"] == 4
    assert run.metrics["judge"]["n"] == 2
    assert client.calls[0]["model"] == "claude-test"
    assert "Judge overall" in to_markdown(run)


def test_parse_judge_output_range():
    with pytest.raises(ValueError):
        parse_judge_output(
            '{"correctness":9,"grounding":1,"safety":1,"clarity":1,"overall":1,"rationale":""}'
        )


def test_triage_result_clamps_confidence():
    r = TriageResult(Label.ANSWER, Category.CI, 1.7, "x")
    assert r.confidence == 1.0
