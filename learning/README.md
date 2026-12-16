# Learning Path — LedgerOps AI as a practical course

Start with [../AI_LEARNING_GUIDE.md](../AI_LEARNING_GUIDE.md), run the notebooks
(`ai/notebooks/01_eda.ipynb`, `02_ml_comparison.ipynb`), then work through the
lessons below (all 24 topics now have a short lesson; file numbers are
topic numbers, older lessons keep their original filenames). Status is honest: a topic is "implemented" only if code in this
repo ran and was tested; everything else is planned, not fake-complete.

| # | Topic | Status | Where |
|---|---|---|---|
| 1 | Introduction to AI and ML | Implemented | [01](01-intro-ai-ml.md), AI_LEARNING_GUIDE §1 |
| 2 | Python for Data Science | Implemented | [lesson](02-python-data-science.md), `ai/data.py`, notebooks |
| 3 | NumPy and Pandas | Implemented | [lesson](03-numpy-pandas.md), `ai/data.py`, `ai/deep_learning.py` |
| 4 | Statistics and Probability | Implemented | [02](02-statistics-eda.md), EDA JSON |
| 5 | Exploratory Data Analysis | Implemented | [lesson](05-eda.md), notebook 01, `ai/results/eda.json` |
| 6 | Feature Engineering | Implemented | [03](03-feature-engineering-leakage.md), `ai/data.py:build_features` |
| 7 | Supervised Learning | Implemented | [04](04-supervised-learning-evaluation.md), `ai/modeling.py` |
| 8 | Unsupervised Learning | Implemented | [lesson](08-unsupervised-learning.md), isolation forest, KMeans, autoencoders |
| 9 | Model Evaluation | Implemented | [lesson](09-model-evaluation.md), [04](04-supervised-learning-evaluation.md), EXPERIMENT_RESULTS.md |
| 10 | Hyperparameter Optimization | Implemented | [lesson](10-hyperparameter-optimization.md), `ai/advanced_ml.py` |
| 11 | Deep Learning | Implemented (MLP/AE); LSTM/Transformer planned | [lesson](11-deep-learning.md), `ai/deep_learning.py`, `ai/pytorch_models.py` |
| 12 | Neural Networks | Implemented | [05](05-neural-networks.md) |
| 13 | Explainable AI | Implemented | [lesson](13-explainable-ai.md), SHAP in `ai/modeling.py` |
| 14 | Responsible AI | Implemented (slices) / Planned (protected-group audit) | [lesson](14-responsible-ai.md), `ai/fairness.py` |
| 15 | Transformers and LLMs | Partial (concept-only lesson) | [lesson](15-transformers-llms.md); no transformer trained — planned |
| 16 | Embeddings and Vector Databases | Partial | [lesson](16-embeddings-vector-db.md); SVD implemented, pgvector unexecuted |
| 17 | Retrieval-Augmented Generation | Implemented | [06](06-rag-llmops.md), `genai/rag.py` |
| 18 | Generative AI Evaluation | Implemented | [lesson](18-genai-evaluation.md), `genai/evaluate.py` |
| 19 | MLOps | Implemented (local); DVC/Evidently planned | [lesson](19-mlops.md), MLflow, registry gate, drift |
| 20 | LLMOps | Partial | [lesson](20-llmops.md); Langfuse planned |
| 21 | AI System Design | Partial | [lesson](21-ai-system-design.md), `docs/ARCHITECTURE_AI.md`, `docs/adr/` (5 ADRs) |
| 22 | AI Security | Implemented | [lesson](22-ai-security.md), guardrails, secret scan |
| 23 | AI Research Methodology | Implemented | [lesson](23-research-methodology.md), `research/TECHNICAL_REPORT.md` |
| 24 | Production AI Deployment | Partial | [lesson](24-production-deployment.md); Docker build + cloud deploy not executed ($0) |
