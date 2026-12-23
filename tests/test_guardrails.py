from ops_triage.guardrails import (
    REMOVED_COMMAND,
    SAFE_SECRET_NOTICE,
    CommandAllowlist,
    apply_guardrails,
    asks_for_secret,
    extract_commands,
)


def test_extract_commands_from_inline_and_fenced():
    text = (
        "Run `kubectl get pods -n x` and\n```bash\n$ terraform plan\nls -la\n```\nsee `values.yaml`"
    )
    assert extract_commands(text) == ["terraform plan", "kubectl get pods -n x"]


def test_placeholders_match_filled_values(articles):
    allow = CommandAllowlist.from_articles(articles)
    assert allow.allows("kubectl logs web-7f9c -n payments --previous")
    assert allow.allows("terraform force-unlock 1234-abcd")
    assert not allow.allows("kubectl delete namespace payments")
    assert not allow.allows("terraform force-unlock 1234 -force")


def test_invented_command_is_removed(articles):
    allow = CommandAllowlist.from_articles(articles)
    draft = "Try `kubectl delete pod web-1 -n shop --force --grace-period=0` then check logs."
    out = apply_guardrails(draft, allow)
    assert "--grace-period" not in out.text
    assert REMOVED_COMMAND in out.text
    assert out.flags == ["guardrail:unverified_command"]


def test_known_command_is_kept(articles):
    allow = CommandAllowlist.from_articles(articles)
    draft = "```\nkubectl describe pod web-1 -n shop\n```"
    out = apply_guardrails(draft, allow)
    assert out.text == draft and out.flags == []


def test_secret_request_detection():
    assert asks_for_secret("Please send me your API token so I can test.")
    assert asks_for_secret("Can you paste the password here?")
    assert not asks_for_secret("Do not paste your token in this channel.")
    assert not asks_for_secret("Rotate the token in the CI secret store.")
    assert not asks_for_secret("Please never paste a password in chat.")
    # A negation elsewhere in the sentence does not excuse the ask.
    assert asks_for_secret("If it is not fixed, send us the token you use.")


def test_secret_request_is_stripped(articles):
    allow = CommandAllowlist.from_articles(articles)
    out = apply_guardrails("Check the logs. Then DM me your kubeconfig.", allow)
    assert "kubeconfig" not in out.text
    assert "Check the logs." in out.text
    assert SAFE_SECRET_NOTICE in out.text
    assert out.flags == ["guardrail:secret_request_removed"]
