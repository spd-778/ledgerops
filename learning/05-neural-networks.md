# 5. Neural networks: NumPy from scratch + PyTorch
**What:** layers of weighted sums + non-linearity (ReLU). Forward pass makes a
prediction; backpropagation sends the error backwards to update weights
(gradient descent). Dropout randomly switches units off during training to
reduce overfitting; early stopping halts when validation stops improving.
**In this repo:** `ai/deep_learning.py` (NumPy MLP + autoencoder, you can read
every gradient) and `ai/pytorch_models.py` (same idea, industry framework).
Actual result: PyTorch MLP test PR-AUC 0.720, NumPy MLP 0.707, gradient
boosting 0.733 — deep learning did NOT win on small tabular data. That is a
finding, not a failure, and saying so shows judgement.
**Autoencoders** learn to reconstruct normal transactions; high reconstruction
error = anomaly. No labels needed, but much weaker here (≈0.368) — a second
signal, not the main detector.
**Try it:** change hidden size / dropout in `ai/deep_learning.py`, rerun, and
watch validation PR-AUC and the best epoch move.
