# 3. NumPy and Pandas
Status: **Implemented**
**Concept in simple words:** NumPy = fast arrays and maths. Pandas = tables (DataFrames) with labelled columns, grouping and time handling.
**LedgerOps connection:** Pandas groupby/shift builds past-only velocity features; NumPy powers the from-scratch MLP in `ai/deep_learning.py`.
**Exercise:** In a notebook, group transactions by account and compute each account's median amount; compare with `amount_vs_past_median`.
**Interview Q1:** DataFrame vs ndarray — when each?
**Interview Q2:** Why is vectorised code faster than Python loops over rows?
