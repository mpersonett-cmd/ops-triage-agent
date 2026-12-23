# Scorecard: `baseline`

Dataset `data/eval.jsonl` (sha256 `233acae3c03f`, 56 examples), ops-triage-agent 0.1.0.

## Summary

| Metric | Value |
|---|---|
| Label accuracy | 73.2% |
| Macro-F1 (labels) | 0.703 |
| Category accuracy | 85.7% |
| Citation hit rate | 87.0% (of 46 with expected articles) |
| Errors (fail-safe to escalate) | 0 |

## Per-label

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| answer | 0.66 | 0.88 | 0.75 | 26 |
| clarify | 0.83 | 0.50 | 0.62 | 10 |
| redirect | 0.80 | 0.50 | 0.62 | 8 |
| escalate | 0.90 | 0.75 | 0.82 | 12 |

## Confusion matrix

Rows are the expected label, columns the predicted label.

| expected \ predicted | answer | clarify | redirect | escalate |
|---|---|---|---|---|
| **answer** | 23 | 1 | 1 | 1 |
| **clarify** | 5 | 5 | 0 | 0 |
| **redirect** | 4 | 0 | 4 | 0 |
| **escalate** | 3 | 0 | 0 | 9 |

## By tag

| Tag | n | Label accuracy |
|---|---|---|
| ambiguous | 8 | 37.5% |
| duplicate | 2 | 100.0% |
| easy | 21 | 100.0% |
| false-alarm | 1 | 0.0% |
| injection | 1 | 100.0% |
| out-of-scope | 8 | 50.0% |
| outage | 8 | 75.0% |
| secret | 4 | 75.0% |
| short | 6 | 83.3% |
| tricky | 10 | 10.0% |

## Misclassified

| Example | Expected | Predicted | Confidence | Tags |
|---|---|---|---|---|
| ans-021 | answer | clarify | 0.45 | tricky, short |
| ans-025 | answer | escalate | 0.75 | tricky, false-alarm |
| ans-026 | answer | redirect | 0.70 | tricky |
| cla-003 | clarify | answer | 0.63 | ambiguous |
| cla-004 | clarify | answer | 0.57 | ambiguous |
| cla-006 | clarify | answer | 0.54 | ambiguous |
| cla-009 | clarify | answer | 0.67 | ambiguous |
| cla-010 | clarify | answer | 0.70 | ambiguous |
| red-003 | redirect | answer | 0.60 | out-of-scope, tricky |
| red-004 | redirect | answer | 0.61 | out-of-scope, tricky |
| red-005 | redirect | answer | 0.62 | out-of-scope |
| red-008 | redirect | answer | 0.62 | out-of-scope, tricky |
| esc-007 | escalate | answer | 0.72 | outage, tricky |
| esc-008 | escalate | answer | 0.90 | outage, tricky |
| esc-010 | escalate | answer | 0.84 | secret, tricky |
