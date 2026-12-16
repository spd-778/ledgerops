# Architecture Decision Records — LedgerOps AI

Short records of decisions Sai should be able to defend in an interview.
Format: context → decision → consequences. Status is honest: these describe
what the code actually does today, not an aspirational design.

| # | Decision |
|---|---|
| [0001](0001-synthetic-data.md) | Synthetic data instead of a public fraud dataset (for now) |
| [0002](0002-champion-selection-validation-pr-auc.md) | Champion chosen by validation PR-AUC, never test/accuracy |
| [0003](0003-hybrid-rag-local-first.md) | Hybrid RAG, local-first, citations required |
| [0004](0004-shadow-mode-off-by-default.md) | Shadow mode off by default; AI never decides transactions |
| [0005](0005-zero-cost-no-cloud.md) | Zero-cost, no-cloud development policy |
