import anthropic
import httpx2
import pytest
from conftest import FakeClient, make_response, valid_payload

from ops_triage.models import Label, Request
from ops_triage.triagers.base import TriageError
from ops_triage.triagers.llm import (
    DEFAULT_MODEL,
    FALLBACK_BETA,
    LLMConfig,
    LLMTriager,
    MalformedOutput,
    parse_output,
)
from ops_triage.triagers.prompts import OUTPUT_SCHEMA, SYSTEM_INSTRUCTIONS

REQ = Request(
    title="Plan wants to destroy cache",
    body="Renamed module cache to redis_cache and terraform plan wants to destroy it. "
    "Ping me at sam@acme.example from 10.1.2.3.",
)


def _triager(articles, responses, **config):
    client = FakeClient(responses)
    return LLMTriager(articles, config=LLMConfig(**config), client=client), client


def test_prompt_assembly(articles):
    triager, client = _triager(articles, [make_response(valid_payload())])
    triager.triage(REQ)
    (call,) = client.calls
    assert call["model"] == DEFAULT_MODEL
    # Stable system prefix: instructions, then the full KB with a cache breakpoint.
    system = call["system"]
    assert system[0]["text"] == SYSTEM_INSTRUCTIONS
    assert "cache_control" not in system[0]
    assert system[1]["cache_control"] == {"type": "ephemeral"}
    assert all(f'id="{a.id}"' in system[1]["text"] for a in articles)
    # Structured output + effort live in output_config.
    assert call["output_config"]["format"] == {"type": "json_schema", "schema": OUTPUT_SCHEMA}
    assert call["output_config"]["effort"] == "low"
    # Refusal fallback is on by default.
    assert call["betas"] == [FALLBACK_BETA] and call["fallbacks"] == "default"
    # The per-request turn has the candidates and the request wrapped as data.
    user = call["messages"][0]["content"]
    assert "KB-012" in user and "<request>" in user


def test_system_prompt_is_byte_stable_across_requests(articles):
    triager, client = _triager(articles, [make_response(valid_payload())] * 2)
    triager.triage(REQ)
    triager.triage(Request("Other", "Something completely different about DNS records."))
    assert client.calls[0]["system"] == client.calls[1]["system"]


def test_redaction_is_applied_before_sending(articles):
    triager, client = _triager(articles, [make_response(valid_payload())])
    result = triager.triage(REQ)
    sent = client.calls[0]["messages"][0]["content"]
    assert "sam@acme.example" not in sent and "10.1.2.3" not in sent
    assert "[REDACTED:email]" in sent
    assert {"redacted:email", "redacted:ipv4"} <= set(result.flags)


def test_secret_adds_note_to_prompt(articles):
    triager, client = _triager(articles, [make_response(valid_payload(label="escalate"))])
    triager.triage(Request("CI", "our config has password=hunter2hunter2 in it, login fails"))
    sent = client.calls[0]["messages"][0]["content"]
    assert "hunter2" not in sent
    assert "secret-like value was detected" in sent


def test_structured_output_parsing(articles):
    usage = {"input_tokens": 50, "output_tokens": 70, "cache_read_input_tokens": 4000}
    triager, _ = _triager(articles, [make_response(valid_payload(), usage=usage)])
    result = triager.triage(REQ)
    assert result.label is Label.ANSWER
    assert result.category.value == "terraform"
    assert result.cited_articles == ["KB-012"]
    assert result.confidence == pytest.approx(0.82)
    assert result.usage.cache_read_input_tokens == 4000


def test_fallbacks_can_be_disabled(articles):
    triager, client = _triager(articles, [make_response(valid_payload())], use_fallbacks=False)
    triager.triage(REQ)
    assert "betas" not in client.calls[0] and "fallbacks" not in client.calls[0]


def test_retries_on_malformed_output(articles):
    responses = [
        make_response("this is not json"),
        make_response(valid_payload(label="maybe")),
        make_response(valid_payload()),
    ]
    triager, client = _triager(articles, responses)
    result = triager.triage(REQ)
    assert len(client.calls) == 3
    assert result.label is Label.ANSWER
    assert "retried:2" in result.flags
    assert result.usage.input_tokens == 3 * 120


def test_retries_on_truncation_then_gives_up(articles):
    responses = [make_response(None, stop_reason="max_tokens")] * 2
    triager, client = _triager(articles, responses, max_attempts=2)
    with pytest.raises(TriageError, match="no valid output after 2 attempts"):
        triager.triage(REQ)
    assert len(client.calls) == 2


def test_refusal_is_not_retried(articles):
    triager, client = _triager(articles, [make_response(None, stop_reason="refusal")])
    with pytest.raises(TriageError, match="declined"):
        triager.triage(REQ)
    assert len(client.calls) == 1


def test_api_errors_become_triage_errors(articles):
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    triager, _ = _triager(articles, [anthropic.APIConnectionError(request=request)])
    with pytest.raises(TriageError, match="could not reach"):
        triager.triage(REQ)


def test_guardrails_apply_to_model_output(articles):
    payload = valid_payload(
        draft_reply="Run `terraform state rm module.cache` and then ask me for your API token.",
        cited_articles=["KB-012", "KB-999"],
    )
    triager, _ = _triager(articles, [make_response(payload)])
    result = triager.triage(REQ)
    assert "state rm" not in result.draft_reply
    assert "API token" not in result.draft_reply
    assert result.cited_articles == ["KB-012"]
    assert {
        "guardrail:unverified_command",
        "guardrail:secret_request_removed",
        "guardrail:unknown_citation_dropped",
    } <= set(result.flags)


@pytest.mark.parametrize(
    "bad",
    [
        "[]",
        '{"label": "answer"}',
        '{"label":"answer","category":"nope","confidence":1,"draft_reply":"x",'
        '"cited_articles":[],"reasoning_summary":""}',
        '{"label":"answer","category":"ci","confidence":"high","draft_reply":"x",'
        '"cited_articles":[],"reasoning_summary":""}',
        '{"label":"answer","category":"ci","confidence":1,"draft_reply":"  ",'
        '"cited_articles":[],"reasoning_summary":""}',
    ],
)
def test_parse_output_rejects_bad_shapes(bad):
    with pytest.raises(MalformedOutput):
        parse_output(bad, {"KB-001"})


def test_config_from_env(monkeypatch):
    monkeypatch.setenv("TRIAGE_MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("TRIAGE_EFFORT", "medium")
    monkeypatch.setenv("TRIAGE_FALLBACKS", "0")
    config = LLMConfig.from_env(top_k=2)
    assert (config.model, config.effort, config.use_fallbacks, config.top_k) == (
        "claude-haiku-5-5",
        "medium",
        False,
        2,
    )
    assert LLMConfig.from_env(model="claude-sonnet-5-5").model == "claude-sonnet-5-5"
