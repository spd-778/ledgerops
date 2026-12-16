# 15. Transformers and LLMs
Status: **Partial — concept + provider abstraction; no transformer trained (planned)**
**Concept in simple words:** Transformers use attention: each token weighs which other tokens matter. LLMs are large transformers trained to predict text; they can hallucinate, so banking use needs retrieval + citations + guardrails.
**LedgerOps connection:** No transformer is trained in this repo. `genai/rag.py` has a provider abstraction (local extractive default, Ollama/OpenAI-compatible opt-in, untested against paid APIs).
**Exercise:** Explain attention in two sentences using a transaction-history analogy; note clearly this is concept knowledge, not built code.
**Interview Q1:** What is attention?
**Interview Q2:** Why not let an LLM approve transactions?
