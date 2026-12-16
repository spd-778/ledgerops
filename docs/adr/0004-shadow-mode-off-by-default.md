# ADR-0004: Shadow mode off by default; AI never decides transactions
Status: Accepted (2026-12-16)
## Context
Existing rule-based fraud service decides REVIEW/REJECTED. The ML model is
trained on synthetic data and must not approve/reject real transactions.
Integration still needs agreement evidence before any promotion discussion.
## Decision
Transaction service calls ai-service only when `AI_SHADOW_MODE=true`
(off by default), 0.5s timeout, failure/bad response never blocks or changes
a transaction, result only logged as rule-vs-AI agreement. API responses set
`human_review_required` for flagged bands; degraded mode falls back to rules.
## Consequences
+ Zero risk to the payment path; evidence accumulates before influence.
− Shadow payload defaults merchant/device/country (not in transaction
request), so shadow scores are approximate until those fields exist.
