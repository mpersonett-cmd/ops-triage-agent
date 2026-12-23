"""Redact PII and secrets before text leaves the process (or lands in a log).

The redactor is intentionally conservative: false positives (an over-redacted
hex string) are cheap, false negatives (a live token sent to a third party)
are not. Every finding is reported so callers can flag the request.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

# Order matters: more specific patterns run first so a private key block is
# reported as a private key rather than as a pile of generic tokens.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
            re.DOTALL,
        ),
    ),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}")),
    (
        "secret_assignment",
        re.compile(
            r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret)"
            r"(\s*[:=]\s*)(['\"]?)[^\s'\"]{6,}\3"
        ),
    ),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    (
        "ipv4",
        re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"),
    ),
]

SECRET_KINDS = frozenset(
    {
        "private_key",
        "aws_access_key",
        "github_token",
        "slack_token",
        "api_key",
        "jwt",
        "bearer_token",
        "secret_assignment",
    }
)
PII_KINDS = frozenset({"email", "ipv4"})


@dataclass
class Redaction:
    text: str
    findings: Counter[str] = field(default_factory=Counter)

    @property
    def has_secrets(self) -> bool:
        return any(kind in SECRET_KINDS for kind in self.findings)

    @property
    def has_pii(self) -> bool:
        return any(kind in PII_KINDS for kind in self.findings)

    @property
    def flags(self) -> list[str]:
        """Stable, human-readable flags, e.g. ``redacted:email``."""
        return [f"redacted:{kind}" for kind in sorted(self.findings)]


def redact(text: str) -> Redaction:
    findings: Counter[str] = Counter()
    for kind, pattern in _PATTERNS:

        def _sub(match: re.Match[str], kind: str = kind) -> str:
            findings[kind] += 1
            if kind == "secret_assignment":
                # Keep the key name so the reader still knows what was there.
                return f"{match.group(1)}{match.group(2)}[REDACTED:secret]"
            return f"[REDACTED:{kind}]"

        text = pattern.sub(_sub, text)
    return Redaction(text=text, findings=findings)
