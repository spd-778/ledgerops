# 11. Deep Learning
Status: **Implemented (MLP/autoencoder); LSTM/Transformer planned**
**Concept in simple words:** Neural nets stack layers of weighted sums + non-linear activations, trained by backpropagation. Powerful with lots of data; not magic on small tables.
**LedgerOps connection:** NumPy MLP (0.707) and PyTorch MLP (0.720) vs GB 0.733 — DL did not win here, reported honestly. LSTM/sequence model is planned, not implemented.
**Exercise:** Run `python -m ai.deep_learning`; find dropout/early-stopping in code and say what each prevents.
**Interview Q1:** Why might trees beat neural nets on tabular data?
**Interview Q2:** What is early stopping?
