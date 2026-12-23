# Contributing

Thanks for taking a look. This project is small on purpose; the bar for changes
is "does the scorecard say it helped?"

## Set up

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Before you open a pull request

```bash
ruff check .
ruff format --check .
pytest -q
triage eval --triager baseline --dataset data/eval.jsonl --fail-under 0.65
```

No test may call a paid API. Use the `FakeClient` in `tests/conftest.py` to
stand in for the Anthropic client.

## Changing behaviour

- **Triager logic or prompts:** run the eval before and after, and paste both
  summary tables into the pull request. A change that improves one tag and
  regresses another is still worth discussing; say so explicitly.
- **The dataset (`data/eval.jsonl`):** add examples, do not edit existing labels
  unless they are wrong, and explain why in the pull request. Changing labels to
  make a number go up is the one thing this project exists to prevent.
  Keep all data synthetic: no real names, hostnames, tickets or credentials.
  Build secret-shaped test strings at runtime (see `tests/test_redact.py`) so
  secret scanners never see them.
- **The knowledge base (`kb/`):** one topic per article, YAML front matter with
  `id`, `title`, `category`, `tags`, and a `## Resolution` section. Commands in
  backticks become the allowlist the guardrails enforce.
- **Updating `reports/baseline.md`:** regenerate it with
  `triage eval --triager baseline --dataset data/eval.jsonl --out reports/`
  whenever the baseline or dataset changes.

## Commit style

Short imperative subject line, a body that says why. One logical change per
pull request.
