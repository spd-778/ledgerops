# 16. Embeddings and Vector Databases
Status: **Partial — SVD embeddings implemented; pgvector schema unexecuted (planned)**
**Concept in simple words:** Embeddings turn text into vectors where similar meaning = close vectors. Vector databases index them for fast similarity search.
**LedgerOps connection:** TruncatedSVD embeddings (dim 15 over 16 chunks) in hybrid RAG; retrieval methods tied at this scale. `genai/pgvector_schema.sql` is optional config, NOT executed (no local Postgres).
**Exercise:** Compare hybrid vs SVD vs hybrid+SVD rows in the RAG evaluation; explain why they tie on 16 chunks.
**Interview Q1:** TF-IDF vs embeddings?
**Interview Q2:** When does pgvector beat in-memory search?
