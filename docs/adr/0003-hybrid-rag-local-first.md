# ADR-0003: Hybrid RAG, local-first, citations required
Status: Accepted (2026-12-16)
## Context
Analysts need policy guidance for flagged transactions. Paid LLM/embedding
APIs violate the $0 policy; confidential bank documents may not be used.
Knowledge base is 4 synthetic policy docs (16 chunks).
## Decision
Hybrid retrieval (TF-IDF + BM25 + TruncatedSVD embeddings) with reranking,
extractive local provider by default (offline, no key, $0), Ollama /
OpenAI-compatible providers opt-in via env only. Every answered response
carries citations; guardrails refuse injection, unrestricted SQL, record
changes and transaction approval; PII is redacted. pgvector schema is
optional config, unexecuted (no local Postgres).
## Consequences
+ Grounded by construction, free, private, evaluable (18-case gate in CI).
− Extractive answers are less fluent than an LLM; on 16 chunks retrieval
methods tie, so embedding value is unproven at this scale. Trained
embeddings + executed pgvector remain planned.
