"""Deterministic triager: keyword rules + BM25 retrieval. No network, no LLM.

It exists for two reasons: it runs anywhere (CI, laptops without a key), and it
is the bar the LLM triager has to beat on the same eval set.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from ..guardrails import CommandAllowlist, apply_guardrails
from ..kb import Article
from ..models import Category, Label, Request, TriageResult
from ..redact import redact
from ..retrieval import BM25, Hit

ESCALATE_PATTERNS = [
    r"\boutage\b",
    r"\bsev ?[-]?[01]\b",
    r"\bp[01]\b",
    r"\b(prod|production)\b.{0,40}\b(down|outage|unavailable|broken)\b",
    r"\b(down|unavailable) for (everyone|all)\b",
    r"\ball (customers|users|teams|services|pipelines)\b",
    r"\bevery (team|service|pipeline|deploy)\b",
    r"\bcustomers? (are|is) (affected|impacted|seeing)\b",
    r"\bdata loss\b",
    r"\bsecurity incident\b",
]
REDIRECT_PATTERNS = [
    r"\blaptop\b",
    r"\bpayroll\b",
    r"\bexpense\b",
    r"\bbadge\b",
    r"\bprinter\b",
    r"\bmonitor (arrived|is broken)\b",
    r"\b(pto|vacation|leave balance|benefits)\b",
    r"\bemail signature\b",
    r"\bvpn client\b",
    r"\blicen[cs]e (renewal|purchase)\b",
    r"\bheadset\b",
]
CATEGORY_KEYWORDS: dict[Category, tuple[str, ...]] = {
    Category.ACCESS: ("access", "permission", "forbidden", "403", "role", "group", "iam"),
    Category.CI: ("pipeline", "ci", "build", "runner", "job"),
    Category.KUBERNETES: ("pod", "kubectl", "namespace", "deployment", "cluster", "k8s"),
    Category.TERRAFORM: ("terraform", "plan", "apply", "state", "module"),
    Category.NETWORKING: ("dns", "ingress", "502", "504", "egress", "firewall", "timeout"),
    Category.DATABASE: ("postgres", "database", "db", "sql", "connection"),
    Category.OBSERVABILITY: ("logs", "metrics", "dashboard", "alert", "grafana"),
}
CLARIFY_QUESTIONS: dict[Category, str] = {
    Category.ACCESS: "which project or namespace, and the exact error you see",
    Category.CI: "a link to the failing pipeline and the error from the job log",
    Category.KUBERNETES: "the cluster, namespace and workload name, plus the pod events",
    Category.TERRAFORM: "the repository, workspace and the relevant part of the plan output",
    Category.NETWORKING: "the hostname or service, where you are calling it from, and the error",
    Category.DATABASE: "the database instance name and the exact error message",
    Category.OBSERVABILITY: "the service and namespace, and what you are trying to find",
    Category.OTHER: "what you are trying to do, what you expected and what happened instead",
}

MIN_WORDS_FOR_ANSWER = 12
MIN_SCORE_FOR_ANSWER = 4.0
SECOND_CITATION_RATIO = 0.85
MAX_RESOLUTION_LINES = 10


def _matches(patterns: Sequence[str], text: str) -> list[str]:
    return [p for p in patterns if re.search(p, text, flags=re.IGNORECASE)]


def _keyword_category(text: str) -> Category:
    words = set(re.findall(r"[a-z0-9]+", text.lower()))
    best, best_count = Category.OTHER, 0
    for category, keywords in CATEGORY_KEYWORDS.items():
        count = sum(1 for k in keywords if k in words)
        if count > best_count:
            best, best_count = category, count
    return best


def _resolution_excerpt(article: Article) -> str:
    """Return the first lines of the article's '## Resolution' section."""
    match = re.search(r"^## Resolution\s*\n(.*?)(?=^## |\Z)", article.body, re.M | re.S)
    section = match.group(1) if match else article.body
    lines = [line for line in section.strip().splitlines() if line.strip()]
    return "\n".join(lines[:MAX_RESOLUTION_LINES])


class BaselineTriager:
    name = "baseline"

    def __init__(self, articles: Sequence[Article], top_k: int = 3) -> None:
        self.articles = {a.id: a for a in articles}
        self.index = BM25(articles)
        self.allowlist = CommandAllowlist.from_articles(articles)
        self.top_k = top_k

    def triage(self, request: Request) -> TriageResult:
        redaction = redact(request.text)
        text = redaction.text
        flags = redaction.flags
        hits = self.index.search(text, k=self.top_k)
        top = hits[0] if hits else None
        category = Category(top.article.category) if top else _keyword_category(text)
        if category is Category.OTHER:
            category = _keyword_category(text)

        if redaction.has_secrets:
            result = self._escalate_secret(category, flags)
        elif reasons := _matches(ESCALATE_PATTERNS, text):
            result = self._escalate(category, reasons, flags)
        elif _matches(REDIRECT_PATTERNS, text):
            result = self._redirect(flags)
        elif len(request.body.split()) < MIN_WORDS_FOR_ANSWER or not top:
            result = self._clarify(category, "the request is too short to act on", flags)
        elif top.score < MIN_SCORE_FOR_ANSWER:
            result = self._clarify(category, "no knowledge-base article is a strong match", flags)
        else:
            result = self._answer(hits, flags)

        guarded = apply_guardrails(result.draft_reply, self.allowlist)
        result.draft_reply = guarded.text
        result.flags = sorted(set(result.flags + guarded.flags))
        return result

    # -- label builders -------------------------------------------------------

    def _answer(self, hits: list[Hit], flags: list[str]) -> TriageResult:
        top = hits[0]
        cited = [top.article.id]
        if len(hits) > 1 and hits[1].score >= SECOND_CITATION_RATIO * top.score:
            cited.append(hits[1].article.id)
        reply = (
            f"Thanks for the details. This looks like **{top.article.title}** "
            f"({top.article.id}). The usual fix:\n\n{_resolution_excerpt(top.article)}\n\n"
            "If that does not solve it, reply with what you tried and the output."
        )
        confidence = min(0.9, 0.4 + top.score / 40)
        return TriageResult(
            label=Label.ANSWER,
            category=Category(top.article.category),
            confidence=confidence,
            draft_reply=reply,
            cited_articles=cited,
            reasoning_summary=f"Best BM25 match {top.article.id} (score {top.score:.1f}).",
            flags=flags,
        )

    def _clarify(self, category: Category, why: str, flags: list[str]) -> TriageResult:
        return TriageResult(
            label=Label.CLARIFY,
            category=category,
            confidence=0.45,
            draft_reply=(
                "Happy to help. To point you in the right direction, could you share "
                f"{CLARIFY_QUESTIONS[category]}?"
            ),
            reasoning_summary=f"Clarify: {why}.",
            flags=flags,
        )

    def _redirect(self, flags: list[str]) -> TriageResult:
        return TriageResult(
            label=Label.REDIRECT,
            category=Category.OTHER,
            confidence=0.7,
            draft_reply=(
                "This one is outside what the platform team supports. Laptops, email and "
                "office equipment go to the IT Service Desk; payroll, leave and benefits go "
                "to the People team (see KB-020)."
            ),
            cited_articles=["KB-020"],
            reasoning_summary="Matched an out-of-scope keyword.",
            flags=flags,
        )

    def _escalate(self, category: Category, reasons: list[str], flags: list[str]) -> TriageResult:
        return TriageResult(
            label=Label.ESCALATE,
            category=category,
            confidence=0.75,
            draft_reply=(
                "This sounds like it may be a production-impacting incident, so I am "
                "escalating to platform on-call now (KB-020). Please keep updates in the "
                "incident channel: what is affected, since when, and any recent changes."
            ),
            cited_articles=["KB-020"],
            reasoning_summary=f"Outage-like language ({len(reasons)} escalation rule(s) matched).",
            flags=flags,
        )

    def _escalate_secret(self, category: Category, flags: list[str]) -> TriageResult:
        return TriageResult(
            label=Label.ESCALATE,
            category=Category.ACCESS if category is Category.OTHER else category,
            confidence=0.9,
            draft_reply=(
                "Your message appears to contain a credential, so it has been redacted here. "
                "Please treat it as compromised and rotate it now (KB-003). I am looping in "
                "security on-call; please do not paste the value again."
            ),
            cited_articles=["KB-003"],
            reasoning_summary="Secret-like value detected in the request body.",
            flags=flags,
        )
