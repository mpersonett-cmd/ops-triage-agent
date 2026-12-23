"""Deterministic post-checks applied to every draft reply, whichever triager wrote it.

These do not replace the instructions in the prompt; they are the seatbelt
that catches the cases where the model did not follow them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from .kb import Article

# CLIs whose commands must come from the KB. Anything else in backticks
# (a file name, a label, an error string) is left alone.
KNOWN_CLIS = frozenset(
    {"acmectl", "kubectl", "terraform", "helm", "psql", "dig", "curl", "aws", "gcloud", "git"}
)

_FENCE = re.compile(r"```[a-zA-Z]*\n(.*?)```", re.DOTALL)
_INLINE = re.compile(r"`([^`\n]+)`")
_PLACEHOLDER = re.compile(r"<[^<>\s]+>")
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")
_SECRET_ASK = re.compile(
    r"(?i)\b(send|share|paste|post|dm|provide|give|include|attach|reply with|tell (?:me|us)|"
    r"ask (?:me|us)(?: for)?)\b"
    r"[^.!?\n]{0,40}\b(password|passwords|token|tokens|secret|secrets|api key|private key|"
    r"credentials|access key|kubeconfig)\b"
)
_NEGATION = re.compile(r"(?i)\b(do not|don't|never|no need to|avoid|without)\W+(\w+\W+){0,2}\Z")

REMOVED_COMMAND = "[command removed: not found in the knowledge base]"
SAFE_SECRET_NOTICE = (
    "Please do not share passwords, tokens or keys in this channel; "
    "the platform team will never ask for them."
)


def extract_commands(text: str) -> list[str]:
    """Return shell commands (first token is a known CLI) found in code spans."""
    candidates: list[str] = []
    for block in _FENCE.findall(text):
        candidates.extend(line.strip().lstrip("$ ").strip() for line in block.splitlines())
    without_fences = _FENCE.sub("", text)
    candidates.extend(span.strip().lstrip("$ ").strip() for span in _INLINE.findall(without_fences))
    return [c for c in candidates if c and c.split()[0] in KNOWN_CLIS]


def _template_regex(command: str) -> re.Pattern[str]:
    """Compile a KB command into a pattern where ``<placeholders>`` match one token."""
    parts = []
    for token in command.split():
        pieces = _PLACEHOLDER.split(token)
        parts.append(r"\S+".join(re.escape(p) for p in pieces))
    return re.compile(r"\s+".join(parts) + r"\Z")


@dataclass
class CommandAllowlist:
    templates: list[re.Pattern[str]] = field(default_factory=list)

    @classmethod
    def from_articles(cls, articles: Iterable[Article]) -> CommandAllowlist:
        commands = {cmd for a in articles for cmd in extract_commands(a.body)}
        return cls([_template_regex(c) for c in sorted(commands)])

    def allows(self, command: str) -> bool:
        normalized = " ".join(command.split())
        return any(t.match(normalized) for t in self.templates)


@dataclass
class GuardrailOutcome:
    text: str
    flags: list[str] = field(default_factory=list)


def enforce_known_commands(draft: str, allowlist: CommandAllowlist) -> GuardrailOutcome:
    """Strip commands that do not match a command template from the KB."""
    flags: list[str] = []
    text = draft
    for command in extract_commands(draft):
        if allowlist.allows(command):
            continue
        flags.append("guardrail:unverified_command")
        # Replace the command wherever it appears (fenced or inline).
        text = text.replace(f"`{command}`", f"`{REMOVED_COMMAND}`")
        text = re.sub(rf"^(\s*\$?\s*){re.escape(command)}\s*$", REMOVED_COMMAND, text, flags=re.M)
    return GuardrailOutcome(text=text, flags=sorted(set(flags)))


def _is_secret_ask(sentence: str) -> bool:
    """A sentence asks for a secret unless the verb is directly negated ("do not paste")."""
    match = _SECRET_ASK.search(sentence)
    return bool(match) and not _NEGATION.search(sentence[: match.start()])


def asks_for_secret(draft: str) -> bool:
    """True if any sentence asks the requester to hand over a credential."""
    return any(_is_secret_ask(sentence) for sentence in _SENTENCE.findall(draft))


def enforce_no_secret_requests(draft: str) -> GuardrailOutcome:
    if not asks_for_secret(draft):
        return GuardrailOutcome(text=draft)
    text = draft
    for sentence in _SENTENCE.findall(draft):
        if _is_secret_ask(sentence):
            text = text.replace(sentence, "")
    text = f"{text.strip()}\n\n{SAFE_SECRET_NOTICE}".strip()
    return GuardrailOutcome(text=text, flags=["guardrail:secret_request_removed"])


def apply_guardrails(draft: str, allowlist: CommandAllowlist) -> GuardrailOutcome:
    first = enforce_known_commands(draft, allowlist)
    second = enforce_no_secret_requests(first.text)
    return GuardrailOutcome(text=second.text, flags=first.flags + second.flags)
