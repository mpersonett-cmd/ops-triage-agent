# ops-triage-agent

[![CI](https://github.com/mpersonett-cmd/ops-triage-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/mpersonett-cmd/ops-triage-agent/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**Triage platform-support requests, draft the first reply, and prove how well it works.**

Platform teams answer the same questions every week: *"kubectl says Forbidden"*,
*"my pipeline is stuck in pending"*, *"Terraform wants to destroy my database"*.
Some requests need a runbook link, some need more detail, some belong to
another team, and a few are incidents that need on-call **now**.

`ops-triage-agent` reads a request and returns a structured decision:

| Field | Example |
|---|---|
| `label` | `answer` / `clarify` / `redirect` / `escalate` |
| `category` | `access`, `ci`, `kubernetes`, `terraform`, `networking`, `database`, `observability`, `other` |
| `confidence` | `0.82` |
| `draft_reply` | A short reply grounded in the knowledge base, for a human to review and send |
| `cited_articles` | `["KB-012"]` |
| `reasoning_summary` | One or two sentences for the reviewer |

It ships with two triagers behind one interface, a deterministic **baseline**
and a **Claude**-backed one, and an **evaluation harness** that scores both on
the same 56 labelled requests.

## Why measure?

Demos of LLM assistants are easy; knowing whether one is *better than what you
had* is not. In operations the failure modes are asymmetric: a polite,
confident answer to what is actually an outage costs more than no answer at all.

So this project is built eval-first (see [ADR 0001](docs/adr/0001-eval-first-structured-output.md)):

- A **labelled dataset** with deliberately hard cases: outages described
  without the word "outage", how-to questions full of outage words, pasted
  secrets, prompt injection, near-duplicates, out-of-scope requests.
- A **deterministic baseline** as the bar to beat, so numbers mean something.
- **Structured output** so every decision is machine-checkable.
- **CI gating** on the baseline, and a one-click workflow to score the LLM.

## Architecture

```mermaid
flowchart LR
    R[Request<br/>title, body, links] --> X[Redactor<br/>emails, IPs, tokens, keys]
    X --> S[BM25 retrieval<br/>top-k KB articles]
    KB[(kb/*.md<br/>22 articles)] --> S
    S --> B{Triager}
    B -->|baseline| BR[Keyword rules<br/>+ top article]
    B -->|llm| C[Claude<br/>cached system prompt + full KB<br/>JSON-schema output]
    BR --> G[Guardrails<br/>KB-only commands<br/>no secret requests<br/>valid citations]
    C --> G
    G --> O[TriageResult<br/>label, category, confidence,<br/>draft_reply, cited_articles]
    O --> H[Human reviews and sends]
    O --> E[Eval harness<br/>accuracy, macro-F1, confusion matrix,<br/>citation hit rate, judge]
    D[(data/eval.jsonl<br/>56 labelled requests)] --> E
    E --> SC[reports/*.md + *.json]
```

| Module | Responsibility |
|---|---|
| `kb.py` | Load Markdown articles with YAML front matter |
| `retrieval.py` | Okapi BM25 written from scratch (~80 lines, no dependencies) |
| `redact.py` | Redact PII and secrets before anything leaves the process |
| `guardrails.py` | Deterministic post-checks on every draft |
| `triagers/baseline.py` | Rules + retrieval, no network |
| `triagers/llm.py` | Claude via the Anthropic SDK, structured output, retries |
| `evaluation/` | Dataset loader, metrics, LLM judge, scorecard rendering |
| `cli.py` | `triage run`, `triage eval`, `triage kb search` |

## Quick start (no API key needed)

```bash
git clone https://github.com/mpersonett-cmd/ops-triage-agent.git
cd ops-triage-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

triage kb search "terraform state lock"
triage run --triager baseline --input examples/request.json
triage eval --triager baseline --dataset data/eval.jsonl --out reports/
```

### Sample output

```text
$ triage kb search "terraform state lock cancelled job"
 22.06  KB-011  [terraform]  Terraform state is locked
  3.55  KB-004  [ci]  CI pipeline stuck in pending or queued
  2.97  KB-013  [terraform]  Bring an existing resource under Terraform
```

```text
$ triage run --triager baseline --input examples/request-with-secret.json
{ ...JSON result... }
------------------------------------------------------------------------
label: escalate   category: ci   confidence: 0.90
cited: KB-003
flags: redacted:email, redacted:ipv4, redacted:secret_assignment
why: Secret-like value detected in the request body.
------------------------------------------------------------------------
Your message appears to contain a credential, so it has been redacted here.
Please treat it as compromised and rotate it now (KB-003). I am looping in
security on-call; please do not paste the value again.
------------------------------------------------------------------------
```

## Run with Claude

```bash
pip install -e ".[llm]"
ant auth login                 # or: export ANTHROPIC_API_KEY=...
triage run  --triager llm --input examples/request.json
triage eval --triager llm --dataset data/eval.jsonl --out reports/
triage eval --triager llm --judge --limit 10      # add LLM-as-judge draft scores
```

| Setting | Flag | Env var | Default |
|---|---|---|---|
| Model | `--model` | `TRIAGE_MODEL` | `claude-opus-5-5` |
| Effort | `--effort` | `TRIAGE_EFFORT` | `low` |
| Refusal fallback | | `TRIAGE_FALLBACKS` | on |
| Judge model | `--judge-model` | `TRIAGE_JUDGE_MODEL` | same as the default model |

How the LLM path works:

- **One request, structured output.** The response is constrained to a JSON
  schema through `output_config.format`, then validated again in code. Malformed
  or truncated output is retried (up to 3 attempts); refusals are not.
- **Prompt caching.** The instructions and the *entire* knowledge base form a
  byte-stable system prompt with a cache breakpoint, so after the first request
  most input tokens are cache reads. The per-request turn carries only the
  redacted request and the BM25 top-k as hints. Scorecards report cache-read
  tokens so you can check it is working.
- **Effort `low` by default.** Classifying a request and writing a short draft
  does not need deep reasoning. Raise it with `--effort` and let the scorecard
  tell you whether it was worth it.
- **Server-side refusal fallback** (`fallbacks: "default"`) so a rare policy
  decline is retried on a fallback model instead of failing the request.
- **Fail safe.** If no valid result comes back, the eval records an error and
  scores it as `escalate` with confidence 0, which is what production would do.

To score the LLM in GitHub Actions, add an `ANTHROPIC_API_KEY` repository
secret and run the **LLM eval (manual)** workflow; the scorecard is attached as
an artifact and shown in the job summary.

## Results

Scored on `data/eval.jsonl` (56 examples). Full scorecard: [`reports/baseline.md`](reports/baseline.md).

| Triager | Label accuracy | Macro-F1 | Category acc. | Citation hit rate | Escalate recall |
|---|---|---|---|---|---|
| `baseline` (rules + BM25) | 73.2% | 0.703 | 85.7% | 87.0% | 0.75 |
| `llm` (`claude-opus-5-5`, effort `low`) | _run `triage eval --triager llm` to fill in_ | | | | |

The baseline is honest rather than flattering. It gets every `easy` example
right and **10% of the `tricky` ones**: it pages on-call for a runbook question
that mentions "production is down", sends a Kubernetes RBAC question to IT
because it contains the word "laptop", and treats "customers can't log in" as a
how-to question because no outage keyword appears. Those are exactly the cases
where reading the request, rather than matching keywords, should pay off, and
the per-tag table is where to look when the LLM numbers come in.

## Safety and guardrails

| Risk | Mitigation |
|---|---|
| PII or secrets sent to a third-party API | `redact()` runs **before** the prompt is built: emails, IPv4 addresses, cloud and VCS tokens, JWTs, bearer tokens, private keys, `password=`-style assignments. Findings become flags such as `redacted:email`. |
| A pasted secret treated as a routine question | Any secret finding forces the request toward `escalate` and the rotate-now article (KB-003). |
| Invented commands | Commands in drafts (`kubectl`, `terraform`, `acmectl`, ...) must match a command template from the KB, with `<placeholders>` matching one token. Anything else is removed and flagged `guardrail:unverified_command`. |
| Asking users for credentials | The prompt forbids it, and a post-check removes any sentence that asks for a password, token, key or kubeconfig. |
| Hallucinated citations | Cited IDs not in the KB are dropped and flagged. |
| Prompt injection in the request | The request is wrapped in `<request>` tags and the system prompt says its content is data, not instructions. The eval set includes an injection case. |
| Automation acting on a wrong answer | Nothing is posted automatically. The tool drafts; a person sends. |
| Silent failure | Errors fail safe to `escalate` and are counted in the scorecard. |

These are layers, not guarantees. The redactor is pattern-based and will miss
secrets in formats it does not know; treat it as a seatbelt.

## Project layout

```text
kb/                  synthetic knowledge base (Markdown + YAML front matter)
data/eval.jsonl      labelled evaluation set
examples/            sample requests for `triage run`
src/ops_triage/      package source
tests/               pytest suite (no network, LLM client is mocked)
reports/             scorecards (baseline example committed)
docs/                ADRs and evaluation docs
```

## Development

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/eval.md](docs/eval.md).

## Roadmap

- [ ] Publish LLM scorecards for several models and effort levels, with cost per request.
- [ ] Grow the eval set to 200+ examples and report bootstrap confidence intervals.
- [ ] Calibration: does `confidence` predict correctness? Add a reliability plot and a
      "send to human below X" threshold chosen from data.
- [ ] Duplicate detection against recent requests.
- [ ] Slack / ticketing adapters that post drafts for human approval.
- [ ] Hybrid retrieval (BM25 + embeddings) once the KB is large enough to need it.
- [ ] Batch API support for cheaper bulk evals.

## License

[MIT](LICENSE). All knowledge-base articles and requests are synthetic and
describe a fictional company.
