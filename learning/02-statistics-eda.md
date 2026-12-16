# 2. Statistics and EDA
**What:** describing data before modelling: medians, distributions, group
comparisons, hypothesis tests.
**In this repo:** median amount legit CAD 68 vs fraud CAD 257; Mann-Whitney U
test p≈2.5e-38 (fraud amounts larger *in the generator* — synthetic warning).
Night/foreign rates differ by class; feature-label correlations rank
amount_to_balance and device age near the top.
**Maths in simple words:** a p-value asks "if there were really no difference,
how surprising is this gap?" Small p = gap is not plausibly chance. It does
not measure how big or useful the gap is — that is effect size / PR-AUC.
**Try it:** open `ai/notebooks/01_eda.ipynb`; change the generator seed and
watch which EDA numbers move.
**Common mistake:** quoting synthetic EDA as real banking insight. Say
"in my synthetic data" every time.
