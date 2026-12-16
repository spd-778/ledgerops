# 22. AI Security
Status: **Implemented**
**Concept in simple words:** Threats: prompt injection, PII leakage, secret exposure, unrestricted tools/SQL, model artifact tampering. Defence: guardrails, redaction, least privilege, scanning, hash-verified artifacts.
**LedgerOps connection:** Guardrail refusals, PII redaction, `scripts/secret_scan.py`, SHA-256 verified model artifact, SECURITY_AND_COST_ASSESSMENT.md.
**Exercise:** Try the injection demo curl in DEMO.md; explain which layer refused it.
**Interview Q1:** Prompt injection example + mitigation?
**Interview Q2:** Why never let an LLM run unrestricted SQL?
