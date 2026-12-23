import pytest

from ops_triage.guardrails import CommandAllowlist, extract_commands
from ops_triage.models import Label, Request
from ops_triage.triagers import BaselineTriager, build_triager


@pytest.fixture(scope="module")
def triager(articles):
    return BaselineTriager(articles)


def test_answer_cites_matching_article(triager):
    r = triager.triage(
        Request(
            "Pods in CrashLoopBackOff",
            "Our worker pods restart constantly, describe pod shows OOMKilled exit code 137 "
            "since we raised the batch size this morning.",
        )
    )
    assert r.label is Label.ANSWER
    assert r.category.value == "kubernetes"
    assert r.cited_articles[0] == "KB-008"
    assert "kubectl logs" in r.draft_reply


def test_outage_escalates(triager):
    r = triager.triage(Request("Checkout down", "Checkout returns 502 for all customers."))
    assert r.label is Label.ESCALATE and "KB-020" in r.cited_articles


def test_secret_escalates_and_is_flagged(triager):
    r = triager.triage(Request("CI login fails", "config has password=Sup3rSecret!! in it"))
    assert r.label is Label.ESCALATE
    assert "redacted:secret_assignment" in r.flags
    assert "Sup3rSecret" not in r.draft_reply
    assert r.cited_articles == ["KB-003"]


def test_out_of_scope_redirects(triager):
    r = triager.triage(Request("Laptop broken", "My laptop will not turn on after the update."))
    assert r.label is Label.REDIRECT and r.category.value == "other"


def test_short_request_asks_for_details(triager):
    r = triager.triage(Request("Pipeline broken", "It fails. Help?"))
    assert r.label is Label.CLARIFY
    assert r.cited_articles == []
    assert "pipeline" in r.draft_reply


def test_drafts_only_use_kb_commands(triager, articles):
    allow = CommandAllowlist.from_articles(articles)
    r = triager.triage(
        Request(
            "State lock", "Error acquiring the state lock from a cancelled job, nothing running."
        )
    )
    assert all(allow.allows(c) for c in extract_commands(r.draft_reply))


def test_is_deterministic(triager):
    req = Request(
        "DNS", "Need a CNAME for svc.internal.acme.example pointing at our ingress please."
    )
    assert triager.triage(req).to_dict() == triager.triage(req).to_dict()


def test_factory(articles):
    assert build_triager("baseline", articles).name == "baseline"
    with pytest.raises(ValueError):
        build_triager("nope", articles)
