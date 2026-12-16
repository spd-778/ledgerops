# 18. Generative AI Evaluation
Status: **Implemented (small smoke set)**
**Concept in simple words:** Measure retrieval (hit@k, MRR), groundedness/citations, refusal correctness, latency and cost — with adversarial cases, not just happy questions.
**LedgerOps connection:** `genai/evaluate.py`: 18 cases, hit@4/refusal/citations 100% (smoke set, not a benchmark), CI regression gate.
**Exercise:** Add one adversarial question to the eval set mentally: what should the assistant do and why?
**Interview Q1:** How do you detect hallucination in RAG?
**Interview Q2:** What belongs in an LLM eval set?
