# ADR-0001: Synthetic data instead of a public fraud dataset (for now)
Status: Accepted (2026-12-16)
## Context
No real banking data may be used. Public sets (PaySim, Kaggle credit-card
fraud) exist but have licensing/realism limits and no merchant/device/country
fields matching LedgerOps features. Interview priority was a working,
explainable pipeline Sai can defend end to end.
## Decision
Deterministic seeded synthetic generator (`ai/data.py`, 12,000 txns, ~1.8%
fraud, overlapping patterns) with leakage-safe, past-only features and a
time-based split. Every metric is labelled synthetic; multi-seed validation
(`ai/multi_seed.py`) measures sampling noise across 5 seeds.
## Consequences
+ Full control of patterns/features; reproducible; no privacy/licence risk.
− Metrics prove the pipeline, not real fraud performance; generator patterns
align with features, so scores are optimistic. PaySim replication is planned
future work, and no resume/interview claim may present these as real results.
