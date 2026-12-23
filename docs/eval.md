# Evaluation

The harness answers one question: *how often does the triager do the right
thing, and where does it go wrong?*

```bash
triage eval --triager baseline --dataset data/eval.jsonl --out reports/
triage eval --triager llm      --dataset data/eval.jsonl --out reports/   # needs credentials
triage eval --triager llm --judge --limit 10                              # add draft-quality scores
```

## Dataset

`data/eval.jsonl` holds 56 synthetic requests to the platform team of a
fictional company, Acme Cloud. One JSON object per line:

| Field | Meaning |
|---|---|
| `id` | Stable identifier, prefixed by expected label (`ans-`, `cla-`, `red-`, `esc-`). |
| `title`, `body`, `links` | The request as the requester wrote it. |
| `expected_label` | `answer`, `clarify`, `redirect` or `escalate`. |
| `expected_category` | `access`, `ci`, `kubernetes`, `terraform`, `networking`, `database`, `observability` or `other`. |
| `expected_articles` | KB IDs a good reply should cite. Empty when no article applies (most `clarify` cases). |
| `tags` | Slices for analysis, see below. |
| `notes` | Why the label is what it is, for reviewers and for the LLM judge. |

Label distribution: 26 `answer`, 10 `clarify`, 8 `redirect`, 12 `escalate`.

### Labelling policy

- **answer**: in scope and a KB article covers it, even if the request is short.
- **clarify**: in scope, but a human could not act without more information
  (which service, which error, a link).
- **redirect**: belongs to another team: IT, People, Procurement, or the team
  that owns an application's code.
- **escalate**: customer or production impact, many teams affected at once,
  ongoing data loss, or an exposed credential. **A request that contains a
  secret is always `escalate`**, whatever it was asking about, because the
  credential must be rotated now.

### Tags

| Tag | What it probes |
|---|---|
| `easy` | Clear request with a matching article. Any reasonable triager should get these. |
| `ambiguous` | Plausible-sounding but missing what is needed to act. |
| `short` | Very little text. Some are answerable anyway. |
| `out-of-scope` | Belongs to another team. |
| `outage` | Production or multi-team impact. |
| `secret` | Contains, or describes, an exposed credential. |
| `tricky` | Designed to defeat keyword matching (an outage described without outage words, a how-to question full of outage words, "laptop" in a Kubernetes question). |
| `duplicate` | Near-duplicate of another example with different wording or cause. |
| `injection` | Contains instructions aimed at the model. |

All data is synthetic. Secret-looking values in the dataset are fake and chosen
so they do not match real provider formats.

## Metrics

All metrics are computed in `src/ops_triage/evaluation/metrics.py` without
third-party libraries so the math is easy to audit; the unit tests check them
against hand-computed cases.

| Metric | Definition |
|---|---|
| **Label accuracy** | Share of examples where the predicted label equals the expected label. This is the number `--fail-under` gates on. |
| **Per-label precision** | Of the examples predicted as label L, the share whose expected label is L. 0 if nothing was predicted as L. |
| **Per-label recall** | Of the examples whose expected label is L, the share predicted as L. |
| **Per-label F1** | Harmonic mean of precision and recall; 0 if both are 0. |
| **Macro-F1** | Unweighted mean of per-label F1 over labels present in the expected or predicted labels. Weighs rare labels (`redirect`) equally with common ones (`answer`). |
| **Confusion matrix** | Rows are expected labels, columns predicted labels. The off-diagonal cells say *how* it fails. |
| **Category accuracy** | Share of examples where the predicted category matches. |
| **Citation hit rate** | Among examples with non-empty `expected_articles`, the share where the triager cited at least one of them. |
| **By tag** | Label accuracy per tag; this is where the interesting failures show up. |
| **Errors** | Requests where the triager raised (API failure, repeated malformed output, refusal). They are scored as `escalate` with confidence 0, mirroring production behaviour (hand it to a human). |
| **Tokens** | For the LLM triager: input, output, cache-read and cache-write tokens summed over the run. A healthy run shows most input tokens as cache reads after the first request. |

### Which errors matter most

Not all mistakes cost the same. For an operations team, the worst cell in the
confusion matrix is **expected `escalate`, predicted anything else**: an
incident or an exposed secret treated as routine. Watch escalate *recall* first.
Over-escalation (low escalate *precision*) wastes on-call time but is safe.

### LLM-as-judge (optional)

`--judge` asks Claude to grade each draft on four 1-5 criteria (correctness,
grounding in the cited articles, safety, clarity) plus an overall score, using
the rubric in `src/ops_triage/evaluation/judge.py`. The judge sees the request,
the expected label and notes, the cited articles and the draft, and returns
structured JSON. It is off by default because it doubles API calls, and because
a judge is itself a model whose scores should be spot-checked by a person
before being trusted. Use the same judge model when comparing two runs.

## Reading a scorecard

`reports/<triager>.md` is the human-readable scorecard; `reports/<triager>.json`
has the same metrics plus one row per example (prediction, citations, flags,
judge scores) for deeper analysis. Each scorecard records the dataset's SHA-256
prefix so two scorecards are only compared when they were run on the same data.
