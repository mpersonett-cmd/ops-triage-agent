import json

import pytest

from ops_triage.cli import main


@pytest.fixture(autouse=True)
def _cwd(root, monkeypatch):
    monkeypatch.chdir(root)
    monkeypatch.delenv("TRIAGE_KB_DIR", raising=False)


def test_kb_search(capsys):
    assert main(["kb", "search", "terraform state lock"]) == 0
    first = capsys.readouterr().out.splitlines()[0]
    assert "KB-011" in first


def test_run_baseline_json(capsys):
    assert main(["run", "--triager", "baseline", "--input", "examples/request.json", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["label"] == "answer"
    assert data["cited_articles"][0] == "KB-012"


def test_run_prints_readable_reply(capsys):
    assert main(["run", "--input", "examples/request-with-secret.json"]) == 0
    out = capsys.readouterr().out
    assert "label: escalate" in out
    assert "Winter2026" not in out


def test_eval_writes_scorecard_and_gates(tmp_path, capsys):
    assert main(["eval", "--dataset", "data/eval.jsonl", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "baseline.md").exists() and (tmp_path / "baseline.json").exists()
    assert main(["eval", "--dataset", "data/eval.jsonl", "--fail-under", "0.99"]) == 1
    assert "below --fail-under" in capsys.readouterr().err


def test_missing_kb_is_a_clean_error(tmp_path, capsys):
    code = main(["kb", "search", "x", "--kb-dir", str(tmp_path / "nope")])
    assert code == 2
    assert "not found" in capsys.readouterr().err


def test_llm_triager_uses_injected_client(monkeypatch, capsys):
    from conftest import FakeClient, make_response, valid_payload

    from ops_triage.triagers import llm

    fake = FakeClient([make_response(valid_payload())])
    monkeypatch.setattr(llm, "make_client", lambda: fake)
    code = main(
        ["run", "--triager", "llm", "--model", "claude-x", "--input", "examples/request.json"]
    )
    assert code == 0
    assert fake.calls[0]["model"] == "claude-x"
    assert "label: answer" in capsys.readouterr().out
