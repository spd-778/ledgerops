# 10. Hyperparameter Optimization
Status: **Implemented**
**Concept in simple words:** Hyperparameters are settings chosen before training (tree depth, learning rate). Search them on validation, never on test.
**LedgerOps connection:** `ai/advanced_ml.py`: seeded randomized search, 13–17 trials/model, trial 0 = baseline so 'tuning helped' is measured.
**Exercise:** Compare baseline vs best validation PR-AUC for tuned GB (0.698 → 0.746) and explain validation overfitting risk.
**Interview Q1:** Random search vs grid search?
**Interview Q2:** How do you stop tuning from overfitting validation?
