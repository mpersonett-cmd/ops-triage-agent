from ops_triage.redact import redact

# Secret-shaped strings are assembled at runtime so the repository never
# contains anything a secret scanner would flag.
AWS_KEY = "AKIA" + "EXAMPLEFAKEKEY01"
GH_TOKEN = "gh" + "p_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
PRIVATE_KEY = "-----BEGIN " + "RSA PRIVATE KEY-----\nMIIEfake\nlines\n-----END RSA PRIVATE KEY-----"


def test_email_is_redacted():
    r = redact("ping me at jo.doe+ops@acme.example please")
    assert "jo.doe" not in r.text
    assert "[REDACTED:email]" in r.text
    assert r.has_pii and not r.has_secrets


def test_ipv4_is_redacted_but_versions_are_not():
    r = redact("runner 10.20.30.40 on version 1.27.3")
    assert "10.20.30.40" not in r.text
    assert "1.27.3" in r.text
    assert r.findings["ipv4"] == 1


def test_provider_tokens_are_redacted():
    text = f"key {AWS_KEY} and token {GH_TOKEN}"
    r = redact(text)
    assert AWS_KEY not in r.text and GH_TOKEN not in r.text
    assert r.findings["aws_access_key"] == 1
    assert r.findings["github_token"] == 1
    assert r.has_secrets


def test_private_key_block_is_one_finding():
    r = redact(f"here:\n{PRIVATE_KEY}\nthanks")
    assert "MIIEfake" not in r.text
    assert r.findings == {"private_key": 1}


def test_secret_assignment_keeps_key_name():
    r = redact("password=Winter2026!ci-bot and api_key: 'abc123def456'")
    assert "Winter2026" not in r.text and "abc123def456" not in r.text
    assert "password=[REDACTED:secret]" in r.text
    assert r.findings["secret_assignment"] == 2


def test_jwt_and_bearer():
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0x.c2lnbmF0dXJlLW5vdA"
    r = redact(f"token {jwt} / Authorization: Bearer 9f8e7d6c5b4a39281706f5e4d3c2b1a0")
    assert jwt not in r.text
    assert "9f8e7d6c5b4a" not in r.text
    assert {"jwt", "bearer_token"} <= set(r.findings)


def test_plain_text_untouched():
    text = "kubectl get pods -n payments returns Forbidden"
    r = redact(text)
    assert r.text == text
    assert not r.findings and r.flags == []


def test_flags_are_sorted_and_stable():
    r = redact("a@b.io 1.2.3.4 password=hunter22")
    assert r.flags == ["redacted:email", "redacted:ipv4", "redacted:secret_assignment"]
