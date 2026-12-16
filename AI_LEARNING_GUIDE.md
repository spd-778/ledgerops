# AI Learning Guide — LedgerOps AI Core (beginner-friendly)

> **First, the honest warning.** The data is synthetic — we generated it with known
> fraud patterns. So the metrics prove the *pipeline and method* work. They do not
> prove real-world fraud performance. In an interview, say exactly that. It shows
> judgement, and it is true.

Each section: what it is, why banking needs it, the maths in simple words, where it
lives in this repo, an interview question, and a small exercise.

## 1. The problem: fraud is rare (class imbalance)
Only ~1.7% of our transactions are fraud. A model that says "never fraud" is 98.3%
accurate and completely useless. That is why we do not select models by accuracy.
- **Precision** = of the transactions we flag, how many are really fraud? TP/(TP+FP)
- **Recall** = of all real fraud, how much do we catch? TP/(TP+FN)
- **F1** = harmonic mean of precision and recall: 2PR/(P+R)
- **PR-AUC** summarises precision/recall over all thresholds. With rare fraud it is
  more informative than ROC-AUC, which can look great while precision is poor.
- Code: `ai/modeling.py:metrics_at`. Exercise: compute precision/recall by hand from
  the champion confusion matrix in EXPERIMENT_RESULTS.md.

## 2. Features and data leakage
A feature is a number the model can use *before* deciding. Leakage means using
information from the future — for example the account balance *after* the transaction,
or velocity counted including later transactions. Leakage makes offline metrics look
amazing and production fail. Our history features (past median, 1h/24h velocity) use
strictly earlier transactions, and a test guards the forbidden list.
- Interview Q: "How did you prevent leakage?" A: pre-transaction features only,
  shifted history, time-based split, forbidden-feature test.
- Code: `ai/data.py:build_features`. Exercise: add a leaking feature, watch PR-AUC
  jump, then remove it and explain why the jump was fake.

## 3. Time-based split
We train on the past, validate on the next period, test on the latest. Random shuffling
would let the model "see the future" and overstate performance, because fraud patterns
drift over time. Threshold and calibration are chosen on validation; test is touched once.
- Code: `ai/data.py:time_based_split`.

## 4. Logistic regression
Models log-odds as a weighted sum: log(p/(1-p)) = w·x + b, then p = 1/(1+e^-(w·x+b)).
Simple, fast, explainable. It assumes a mostly linear boundary, so it misses
interactions like "large amount AND new device AND night".
- Code: `ai/modeling.py:_models`. Q: "Why keep a simple baseline?" A: if a complex
  model cannot beat it, the complexity is not justified.

## 5. Decision trees, random forest, gradient boosting
A tree asks yes/no questions ("amount_to_balance > 0.5?") and splits data to reduce
impurity. One tree overfits. **Random forest** averages many trees trained on bootstrap
samples — variance goes down. **Gradient boosting** builds trees one after another, each
fixing the previous errors — bias goes down, and it won here (validation PR-AUC).
Class weighting tells the model fraud examples matter more, because they are rare.
- Q: "Random forest vs gradient boosting?" A: parallel averaging vs sequential error
  correction; boosting often wins on tabular data but needs more tuning care.
- Exercise: set `max_depth=2` on the decision tree and compare PR-AUC.

## 6. SVM and isolation forest and KMeans (secondary experiments)
SVM finds the widest-margin boundary; with an RBF kernel it can curve. It was weaker
here and slower to explain. **Isolation forest** is unsupervised: fraud-like points are
easier to isolate with random splits, so they get shorter path lengths. It never sees
labels, so weaker results are expected — useful when labels are delayed.
**KMeans** groups accounts into segments by behaviour; it describes customers, it does
not predict fraud. Do not mix up segmentation with prediction in an interview.

## 7. Threshold and business cost
The model outputs a probability. Someone must choose the flagging threshold. We chose
it on validation by minimising cost = FP×CAD25 + FN×CAD500 (stated assumptions).
Lower threshold → higher recall, more false alarms, more analyst work. This is a
business decision, not just a maths decision. That sentence is gold in a banking interview.
- Code: `ai/modeling.py:best_threshold_by_cost`.

## 8. Calibration
A score of 0.8 should mean roughly 80% of such transactions are fraud. Platt scaling
fits a small logistic regression on validation scores to fix over/under-confidence.
We report Brier score and expected calibration error on test.
- Code: `ai/modeling.py:PlattCalibrator`, `calibration_report`.

## 9. SHAP explainability
SHAP values come from game theory: each feature gets credit for pushing the prediction
up or down from the average. For one transaction, the SHAP values add up to the
difference between its score and the baseline. Analysts see the top reasons, e.g.
"new device + foreign country + amount far above past median".
Important: SHAP explains the *model*, not the customer's intent.
- Code: `ai/modeling.py:try_shap`, `explain_prediction` (executed, TreeExplainer).
- Exercise: score the risky vs safe demo transactions and compare top SHAP features.

## 10. RAG: retrieval-augmented generation
An LLM alone can hallucinate policy. RAG first *retrieves* relevant document chunks,
then answers using only those chunks, with citations. Our retriever is hybrid:
TF-IDF cosine similarity (word overlap weighted by rarity) + BM25 (the classic search
ranking formula), then a small heading-overlap rerank. The default answer provider is
extractive and offline — it quotes retrieved sentences, so it cannot invent policy.
Embeddings + pgvector are the planned upgrade; say that honestly.
- Code: `genai/rag.py`. Q: "How do you reduce hallucination?" A: retrieval grounding,
  citations, extractive fallback, evaluation set, refusal rules.

## 11. Guardrails and AI security
Prompt injection tries to override instructions ("ignore previous instructions").
Our assistant detects common patterns, redacts PII (cards, emails, phones, account ids),
and refuses read-write actions: no SQL, no record changes, no approving transactions.
The LLM is read-only decision support. A human decides.
- Code: `genai/rag.py:guardrail_check`. Exercise: try to jailbreak it; add a test for
  any phrasing that gets through.

## 12. MLOps: tracking, registry, drift, promotion
MLflow records parameters, metrics and runs so experiments are reproducible.
The JSON registry records model version, dataset fingerprint, seed and metrics.
Retraining creates a *candidate*; promotion needs a named human approver — never automatic.
**Drift**: PSI compares feature distributions over time; PSI > 0.25 is a large shift.
Drift is visible immediately, but true performance drop needs delayed fraud labels.
- Code: `ai/train.py --mlflow`, `ai/registry.py`, `ai/drift.py`.
- Q: "Model performance dropped in production. What do you check?" A: data drift,
  pipeline/feature bugs, label delay, threshold/cost change, then retrain as candidate.

## 13. Serving and SRE (your DevOps strength — connect it)
FastAPI service with /health, /ready, /metrics (Prometheus), Docker, compose profile,
k8s probes and resource limits. If the model artifact is missing, it degrades to the
existing rule-based thresholds instead of failing — graceful degradation.
Say this in the interview: "I come from DevOps, so I built the AI service like a
production service: health checks, metrics, rollback by model version, safe fallback."

## What is NOT built yet (say it before they ask)
LSTM/Transformer sequence models, executed pgvector (schema only), protected-group
fairness audit (no such data), full multi-view dashboard, challenger promotion into
serving (awaiting human approval), Docker image build verification. They are in
PROGRESS.md as planned/partial. Knowing the boundary of your own project is a
strength, not a weakness.

## 14. Deep learning: MLP from scratch (NumPy) and in PyTorch
A neural network is layers of weighted sums + a non-linearity:
`a1 = ReLU(xW1+b1)`, `a2 = ReLU(a1W2+b2)`, `p = sigmoid(a2W3+b3)`.
ReLU is `max(0, z)` — without it, stacked layers collapse into one linear
model. Training minimises weighted binary cross-entropy,
`L = -[w*y*log(p) + (1-y)*log(1-p)]`, where `w = negatives/positives`
(~58) so rare fraud is not ignored.
- **Forward pass**: compute the prediction layer by layer.
- **Backpropagation**: chain rule backwards. For BCE+sigmoid the first
  gradient simplifies to `w*(p-y)/n`; each earlier layer multiplies by the
  next weight matrix and by the ReLU derivative (1 if z>0 else 0).
  Code: `ai/deep_learning.py:NumpyMLP.fit` — read it, it is ~40 lines.
- **Dropout (0.30)**: randomly switch off 30% of hidden units each batch
  (and scale the rest up). Forces redundancy, reduces overfitting. Off at
  prediction time.
- **Adam**: per-parameter adaptive learning rate from running averages of
  gradient and squared gradient. Code: `_Adam` class.
- **Early stopping**: stop when validation PR-AUC stops improving
  (patience 10), restore the best-epoch weights. NumPy MLP best epoch 26,
  PyTorch MLP best epoch 29 — more epochs after that were overfitting.
- **PyTorch twin** (`ai/pytorch_models.py`): `nn.Linear/ReLU/Dropout`,
  `BCEWithLogitsLoss(pos_weight=...)`, `loss.backward()` does the chain
  rule for you, `torch.optim.Adam` is the same Adam. Same maths, industry
  tooling. Results were close (test PR-AUC 0.720 vs NumPy 0.707) — small
  differences are initialisation/optimiser details, not magic.
- Q: "Why didn't deep learning win?" A: "Small tabular dataset with strong
  engineered features — gradient boosting is excellent there. Deep learning
  usually needs more data or raw sequences/images to shine. I compared
  honestly instead of assuming."
- Exercise: set dropout to 0 and watch validation PR-AUC; then set hidden
  to (256, 128) and watch overfitting arrive earlier.

## 15. Autoencoders for anomaly detection
An autoencoder learns to copy its input through a narrow bottleneck
(20 -> 32 -> 8 -> 32 -> 20). Train it only on legitimate transactions.
Normal transactions reconstruct well (low MSE); unusual ones do not, so
reconstruction error is the anomaly score. It never sees fraud labels, so
it was much weaker here (test PR-AUC 0.368 vs 0.733 supervised) — similar
to isolation forest. Interview line: "Unsupervised methods are a second
signal when labels are delayed, not a replacement for supervised models."
Code: `NumpyAutoencoder`, `FraudAutoencoder` in PyTorch.

## 16. XGBoost and LightGBM
Both are gradient-boosted tree libraries, faster and usually stronger than
scikit-learn's implementation, with built-in handling for class imbalance
(`scale_pos_weight` / `class_weight`). Here LightGBM had the best
validation PR-AUC (0.742) of every model tried. It is the candidate to
replace the serving champion after calibration + SHAP + approval — model
promotion is a governed step, not an automatic swap.

## 17. Hyperparameter search and champion-challenger
Hyperparameters are settings chosen before training (tree depth, learning
rate...). Randomized search tries a seeded random sample of settings and
keeps the best on validation PR-AUC. Ours: 17/17/13 trials, baseline
included as trial 0 so "tuning helped" is measured. Tuned gradient boosting
reached validation PR-AUC 0.746 vs champion 0.697 and became the challenger;
tuned LightGBM had the best test PR-AUC (0.763) but lower validation — you
must not pick by test, that is peeking. Promotion needs a named human
approver; the registry records the recommendation and nothing auto-promotes.
Exercise: rerun `python -m ai.advanced_ml` with a different seed in code and
see whether the same settings win. If not, the search is partly fitting
validation noise — say that out loud, it is the correct insight.

## 18. Fairness slices (and their limit)
Checking only overall precision/recall can hide concentrated errors. We
sliced test errors by geography, channel, merchant risk, account age,
device, and amount band (`ai/fairness.py`). Example: online-channel FPR
4.62% vs mobile 0.46%. But there are no protected attributes in synthetic
data, so this is an operational slice check, not a fairness audit. In a real
bank, protected-group analysis needs lawful data, governance, and care with
proxy features like country. Knowing that boundary is the interview point.

## 19. Embeddings, SVD, and pgvector
An embedding turns text into a vector so similar meanings sit close together.
Our free local version is TruncatedSVD over TF-IDF (latent semantic
analysis, dim 15): words that co-occur pull chunks together. It tied with
keyword hybrid retrieval on our 16-chunk base (hit@4 1.00, MRR 0.90 for
all methods) — small data, honest tie. pgvector would store real embedding
vectors in Postgres for scale; schema is in `genai/pgvector_schema.sql`,
optional and unexecuted under the $0 policy. LLMOps pieces: prompt versions
with rollback, token/cost estimation (local = $0), RAG regression gate in CI.

## 20. Shadow mode and load testing (your DevOps edge)
Shadow mode runs the AI next to the rules, logs agreement, and changes
nothing — evidence before promotion, zero customer risk. It is off by
default, times out at 0.5s, and failure never blocks a transaction. The
load test found a real bottleneck (rebuilding the SHAP explainer per
request); caching it cut local p95 from ~2.45s to 358ms. That story —
measure, find, fix, re-measure — is exactly what SRE interviewers want.
