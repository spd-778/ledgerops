# 1. Introduction to AI and ML (LedgerOps version)
**What:** ML = learning patterns from examples instead of hand-writing rules.
Our old fraud service was rules ("amount ≥ 5000 → reject"). The AI layer learns
from labelled transactions which combinations look like fraud.
**Why banking cares:** fraud patterns change; rules miss small-amount fraud and
flag genuine large payments. In our synthetic test the rule baseline caught
very little fraud (test PR-AUC 0.026) vs gradient boosting 0.733.
**Key idea:** the model outputs a probability, not a decision. A human analyst
decides. That one sentence separates decision support from auto-rejection.
**Try it:** `python -m ai.train`, then compare `rule_based_baseline` vs
`gradient_boosting` in `ai/results/experiment_results.json`.
**Interview Q:** "Rules vs ML?" A: rules are transparent but brittle and
amount-only here; ML uses behaviour features and ranks risk, but needs labels,
monitoring, and explainability. We keep rules as baseline + fallback.
