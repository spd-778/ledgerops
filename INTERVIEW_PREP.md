# Interview Prep — LedgerOps AI (only what was actually built)

Simple words you can say out loud. Numbers are from EXPERIMENT_RESULTS.md
(synthetic data — always say that part).

**Q: Tell me about LedgerOps.**
"LedgerOps is my banking project. It started as a DevOps project — three microservices
for accounts, transactions and fraud checks, with Docker, Kubernetes, CI/CD and
Prometheus/Grafana. Then I extended it with an AI layer for fraud detection and an
investigation assistant, because that is the direction I want to grow in."

**Q: What was wrong with the old fraud service?**
"It only checked the amount. Above 2,000 dollars it flagged for review, above 5,000
it rejected. But a lot of fraud is small amounts, and a lot of large payments are
genuine. In my synthetic test data, the rule caught very little fraud. Amount alone
is a weak signal."

**Q: What data did you use?**
"Synthetic data that I generated myself, 12,000 transactions, about 1.7% fraud.
I injected patterns like night-time transactions, new device, foreign country,
crypto or gift-card merchants, and bursts of transactions. I am clear that this is
teaching data — the metrics prove my pipeline works, not real-world performance.
Next step would be a public dataset like PaySim."

**Q: How did you avoid data leakage?**
"Every feature must be known before the transaction is decided. Velocity and past
median use only earlier transactions of the same account. I also split by time —
train on the past, test on the future — and I have a test that blocks forbidden
features like the label itself."

**Q: Which models did you compare, and which won?**
"Logistic regression, decision tree, random forest, gradient boosting and SVM,
plus the rule baseline. Gradient boosting won on validation PR-AUC. On the unseen
test set it had PR-AUC about 0.73, precision about 0.43 and recall about 0.77.
So it catches roughly three quarters of the fraud, and a bit under half of its
flags are real fraud in this synthetic data. The rule baseline was far behind."

**Q: Why PR-AUC and not accuracy?**
"Fraud is rare, so accuracy lies. A model that flags nothing is about 98% accurate
and catches zero fraud. PR-AUC focuses on precision and recall for the rare class,
which is what matters operationally."

**Q: How did you choose the threshold?**
"By business cost on the validation set. I assumed a false alarm costs 25 dollars
of analyst time and customer friction, and a missed fraud costs 500. The threshold
that minimised total cost was chosen. In a real bank, that cost discussion happens
with the business — it is not only a technical decision."

**Q: How do you explain a prediction to an analyst?**
"I use SHAP. For each transaction it shows which features pushed the risk up or
down, like new device or amount far above the customer's usual spending. The
analyst sees the score, the main reasons, the model version and an audit id.
The model advises; the human decides. It never rejects a real transaction alone."

**Q: What is the GenAI part?**
"An investigation assistant using RAG. I wrote synthetic policy documents, split
them into chunks, and retrieve with a hybrid of TF-IDF and BM25. The answer quotes
the retrieved policy with citations, so it is grounded. The default mode works
offline with no API key. It also has guardrails — it refuses prompt injection,
redacts personal information, and cannot run SQL or approve transactions.
Embeddings with pgvector are my planned upgrade."

**Q: How did you evaluate the assistant?**
"I made 18 test questions — normal, ambiguous and adversarial. Retrieval hit the
expected document every time in that small set, refusals were correct, and every
answer had citations. It is a small synthetic set, so I treat it as a smoke test,
not a benchmark."

**Q: What about MLOps?**
"I track experiments in MLflow, keep a model registry with dataset fingerprint and
seed, and retraining only creates a candidate — a person must approve promotion.
I also have a drift check using PSI, because fraud patterns change over time.
From my DevOps background, the AI service has health checks, Prometheus metrics,
Docker and Kubernetes manifests, and if the model is unavailable it falls back to
the old rules instead of failing."

**Q: What are the limitations? What would you do next?**
"Synthetic data is the biggest limitation. Next I would use a public dataset
like PaySim, collect shadow-mode agreement data, get the tuned challenger
approved and promoted properly, and only then let it influence analyst
queues — still with a human deciding."

**Q: Why does this matter for a bank?**
"A model is only useful if analysts trust it and it runs safely in production.
So I focused on explainability, human oversight, audit trails and reliability,
not only on the metric. That is the part I want to learn more about in TLAP."

**Q: Did you try deep learning?**
"Yes, two ways. First I wrote an MLP from scratch in NumPy — forward pass,
backpropagation, dropout, Adam and early stopping — so I understand the
maths. Then I built the same model in PyTorch, which is what industry
uses. Both were close to gradient boosting but did not beat it on this
small tabular dataset. That is expected, and I would rather report that
honestly than claim deep learning is always better."

**Q: Explain backpropagation in simple words.**
"The network makes a prediction and we measure the error. Backpropagation
uses the chain rule to work out how much each weight contributed to that
error, layer by layer backwards. Then the optimiser, Adam in my case,
nudges every weight a small step in the direction that reduces the error.
Repeat over many batches and the loss goes down — in my NumPy model from
about 1.25 to 0.23."

**Q: What is dropout and early stopping?**
"Both fight overfitting. Dropout randomly switches off some neurons during
training so the network cannot rely on one path. Early stopping watches
validation performance and stops training when it stops improving, keeping
the best weights. My models stopped around epoch 26 to 29."

**Q: What is an autoencoder and why was it weaker?**
"It learns to reconstruct normal transactions through a narrow bottleneck.
Unusual transactions reconstruct badly, so reconstruction error is the
anomaly score. It never sees fraud labels, so it was much weaker than the
supervised models — PR-AUC about 0.37 against 0.73. It is a second signal
when labels are delayed, not a replacement."

**Q: XGBoost or LightGBM — what did you find?**
"I ran both. LightGBM had the best validation PR-AUC of all models, about
0.74, so it is my candidate to replace the current champion. But I have
not promoted it yet — first calibration, SHAP explanations and a human
approval step. In a bank you do not swap a model silently."

**Q: Did you tune hyperparameters? How?**
"Yes, seeded randomized search for LightGBM, gradient boosting and random
forest, scored on validation PR-AUC, with the untuned baseline included so
I could measure whether tuning helped. Tuned gradient boosting reached
validation PR-AUC about 0.75 against 0.70 for the serving champion, so it
is recorded as the challenger. I have not promoted it — that needs a human
approval step, and I also calibrated it and ran SHAP before recommending."

**Q: How do you check fairness?**
"I sliced test errors by channel, geography, merchant risk, device and
account age. For example the online channel had a much higher false
positive rate. But I am clear about the limit: my synthetic data has no
protected attributes, so this is an operational slice check, not a real
fairness audit. That would need governed data and proxy-feature review."

**Q: Embeddings or keyword search for RAG?**
"I compared three: TF-IDF plus BM25 hybrid, SVD semantic embeddings, and
all three combined. On my small 16-chunk knowledge base they tied — hit
rate at 4 was 100 percent for all. I kept the combined version and wrote
the pgvector schema as the scale-up path, but I did not provision a
database because of my zero-cost constraint. I would rather report the tie
than claim embeddings magically won."

**Q: How would you roll this out safely?**
"Shadow mode first. The transaction service can call the AI service with a
feature flag, log how the AI band compares with the rule decision, and
ignore the AI answer for the actual outcome. It times out quickly and a
failure never blocks a transaction. Only after agreement data and human
approval would the model influence decisions, and even then as decision
support for an analyst."
