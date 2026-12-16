# 14. Responsible AI
Status: **Implemented (operational slices); protected-group audit planned**
**Concept in simple words:** Models must be fair, private, accountable, and human-supervised. Check error rates across groups; never auto-decide high-impact outcomes.
**LedgerOps connection:** `ai/fairness.py` operational slices (channel/geography/device), human-in-the-loop bands, model/data cards. No protected attributes exist in synthetic data, so no protected-group audit is claimed.
**Exercise:** Read the fairness section of EXPERIMENT_RESULTS.md; state the limit in one interview sentence.
**Interview Q1:** How would you audit fairness with real data?
**Interview Q2:** Why human-in-the-loop for fraud decisions?
