# 6. RAG and LLMOps
**What:** Retrieval-Augmented Generation = retrieve relevant policy chunks
first, then generate an answer grounded in them with citations, instead of
letting an LLM guess from memory.
**Pipeline here:** synthetic policy docs → chunks → hybrid retrieval
(TF-IDF + BM25 + SVD semantic embeddings) → extractive local answer with
citations, offline, $0. Guardrails refuse prompt injection, SQL, record
changes, and transaction approval; PII is redacted.
**LLMOps:** prompt registry with versions + rollback (`genai/prompts.json`),
token/cost estimation (local = CAD 0), evaluation set with hit@k / refusal /
citation metrics, and a CI regression gate so a prompt or retrieval change
that breaks grounding fails the build.
**Try it:** `python -m genai.evaluate` and compare hybrid vs svd vs
hybrid_svd hit@1/hit@4/MRR in `genai/results/rag_evaluation.json`.
**Interview Q:** "How do you stop hallucinations?" A: retrieve first, cite
sources, say-so-if-unknown prompt rule, evaluation gate, human decides.
