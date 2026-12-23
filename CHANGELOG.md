# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-23

### Added
- `baseline` triager: keyword rules plus BM25 retrieval, no network access.
- `llm` triager: Claude via the Anthropic Python SDK with structured JSON output,
  prompt caching of the system prompt and knowledge base, server-side refusal
  fallback, and retries on malformed output.
- Redactor for emails, IPv4 addresses, provider tokens, JWTs, bearer tokens,
  private keys and `password=`-style assignments; applied before any API call.
- Guardrails on every draft: commands must match a knowledge-base template,
  requests for secrets are removed, unknown citations are dropped.
- Synthetic knowledge base of 22 articles for the fictional Acme Cloud platform.
- Evaluation harness: 56 labelled requests, label accuracy, macro-F1, per-label
  precision and recall, confusion matrix, category accuracy, citation hit rate,
  per-tag accuracy, optional LLM-as-judge rubric, Markdown and JSON scorecards,
  and `--fail-under` gating.
- CLI: `triage run`, `triage eval`, `triage kb search`.
- CI on Python 3.11-3.13 with a baseline eval gate, and a manual LLM eval workflow.
