# 3. Feature engineering and leakage
**What:** turning raw transactions into numbers known *before* the decision:
log amount, amount vs past median, 1h/24h velocity (past only), device age,
foreign flag, merchant risk prior.
**Leakage:** using future information (balance after, later transactions,
label-derived merchant risk learned on all data). Offline scores inflate;
production collapses. Guards here: shifted history, time-based split,
FORBIDDEN_FEATURES test, fixed merchant-risk prior not learned from labels.
**Try it:** add `balance_after` as a feature, retrain, watch PR-AUC jump —
then explain why that jump is fake and remove it.
**Interview Q:** "How did you prevent leakage?" A: pre-transaction features
only, strictly-past windows, time split, forbidden-feature test.
