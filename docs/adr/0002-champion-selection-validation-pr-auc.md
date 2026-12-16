# ADR-0002: Champion chosen by validation PR-AUC, never test/accuracy
Status: Accepted (2026-12-16)
## Context
Fraud is ~1.7% of transactions, so accuracy rewards predicting "legit".
Several models were compared; tuned LightGBM had the best *test* PR-AUC
(0.763) while tuned gradient boosting had the best *validation* PR-AUC
(0.746 vs champion 0.697).
## Decision
Select champion/challenger on validation PR-AUC only; calibrate (Platt) and
choose the alert threshold by stated business cost (FP CAD 25, FN CAD 500)
on validation; touch test once for reporting. Promotion needs a named human
approver; nothing auto-promotes. Multi-seed means overlap within std, so no
model is claimed clearly superior.
## Consequences
+ No test-set peeking; threshold reflects analyst cost, not 0.5 default.
− Validation selection can overfit validation (small fraud counts); the
"best test" model may not be served. That honesty is the interview point.
