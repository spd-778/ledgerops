# 4. Supervised learning and evaluation under imbalance
**Models compared:** logistic regression, decision tree, random forest,
gradient boosting, SVM, XGBoost, LightGBM, MLPs — same split, same features.
**Why PR-AUC:** fraud ≈1.7%, so accuracy lies (flag-nothing = ~98% accurate,
0 fraud caught). Precision = TP/(TP+FP), recall = TP/(TP+FN), PR-AUC
summarises the precision/recall trade-off over thresholds.
**Threshold = business decision:** chosen on validation by cost
FP×CAD25 + FN×CAD500 (stated assumptions). Calibration (Platt) makes 0.8 mean
≈80%. Hyperparameter search (`ai/advanced_ml.py`) is seeded random search
scored on validation PR-AUC, baseline included as trial 0, test touched once.
**Try it:** in EXPERIMENT_RESULTS.md, find a model with higher recall but
lower precision and explain the analyst-workload trade-off out loud.
