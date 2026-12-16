# 20. LLMOps
Status: **Partial — prompt registry/rollback + eval gate; Langfuse planned**
**Concept in simple words:** LLMOps versions prompts, embedding/knowledge-base versions, and evaluates every change like code, with token/cost/latency tracking.
**LedgerOps connection:** Prompt registry v1.1.0 + v1.0.0 rollback test, token/cost estimator (local = $0), RAG CI gate. Langfuse/tracing is planned, not implemented.
**Exercise:** Find the prompt version in a `/rag/query` response; explain why prompt changes need regression tests.
**Interview Q1:** Why version prompts?
**Interview Q2:** How do you roll back a bad prompt?
