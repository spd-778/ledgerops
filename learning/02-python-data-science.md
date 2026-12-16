# 2. Python for Data Science
Status: **Implemented**
**Concept in simple words:** Python is the glue: load data, clean it, train models, serve APIs. Libraries do the maths; your job is correct data flow and honest evaluation.
**LedgerOps connection:** `ai/data.py` generates/validates/features; `ai/train.py` trains; FastAPI serves. Notebooks 01–02 run the same code interactively.
**Exercise:** Run `python -m ai.train` and find where train/validation/test are created. Change the seed and watch metrics move.
**Interview Q1:** Why Python for ML?
**Interview Q2:** What breaks if feature code differs between training and serving? (Answer: training-serving skew; we share `features_from_single` definitions.)
