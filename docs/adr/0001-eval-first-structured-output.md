# ADR 0001: Eval-first design with structured output

- **Status:** Accepted
- **Date:** 2026-12-23

## Context

Platform teams get a steady stream of support requests: access, CI, Kubernetes,
Terraform, networking, databases. Many are answered by an existing runbook; some
need more detail; some belong elsewhere; a few are incidents. An LLM can draft
first replies, but in operations a confident wrong answer is worse than no
answer: telling someone to `force-unlock` state during a live apply, or
treating an outage as a how-to question, costs real time.

The usual way LLM assistants get built is demo-driven: try a few prompts, they
look good, ship. That gives no way to tell whether a prompt change helped, no
way to compare against something simpler, and no early warning when behaviour
drifts after a model upgrade.

## Decision

1. **The eval set comes first and is the product's acceptance test.** A labelled
   dataset (`data/eval.jsonl`) with deliberately hard cases (ambiguous requests,
   out-of-scope requests, outages phrased without the word "outage", pasted
   secrets, prompt injection, near-duplicates) defines what "works" means. Every
   triager is scored on the same set with the same metrics.

2. **A deterministic baseline sits behind the same interface as the LLM.** The
   `baseline` triager (keyword rules + BM25) is cheap, explainable and runs in
   CI without secrets. It is the bar the LLM must beat, and it keeps the harness
   honest: if the baseline scores 100%, the dataset is too easy.

3. **The model returns structured output, not prose.** The LLM triager asks for
   JSON constrained by a schema (`label`, `category`, `confidence`,
   `draft_reply`, `cited_articles`, `reasoning_summary`) using the Messages API's
   `output_config.format`. That makes results machine-checkable: labels can be
   scored, citations validated against real KB IDs, and drafts post-processed
   by deterministic guardrails. The code still validates the JSON and retries
   on malformed output, because a schema guarantee is not a business-rule
   guarantee.

4. **Guardrails are code, not just prompt text.** Redaction happens before any
   text leaves the process. Commands in drafts must match a command template
   from the KB. Requests for secrets are stripped. Failures fail safe: an
   unrecoverable error becomes an `escalate` to a human, and the eval counts it.

5. **A human sends every reply.** The tool drafts; it never posts.

## Consequences

- Changing a prompt, the model or the effort level is an experiment with a
  number attached, not a matter of taste. The manual `eval-llm` workflow makes
  that number cheap to get.
- The dataset needs care. Labels encode policy decisions (is a pasted password
  an `escalate`? yes); those choices are documented in `docs/eval.md` and in
  each example's `notes`.
- 56 examples is enough to catch large regressions and compare approaches, not
  to resolve differences of a point or two. Confidence intervals would need a
  larger set; that is on the roadmap.
- Structured output ties the LLM path to models and APIs that support JSON
  schema constraints. That is acceptable for a first release.

## Alternatives considered

- **Free-text replies with a regex to extract the label.** Rejected: brittle,
  and every parsing failure becomes a silent mislabel.
- **Agentic tool use (let the model search the KB itself).** Deferred. With a KB
  this size, putting the whole KB in a cached system prompt is simpler, cheaper
  per request and easier to evaluate. Retrieval still runs and its top hits are
  passed as hints.
- **No baseline, LLM only.** Rejected: without a reference point, an accuracy
  number cannot be interpreted.
