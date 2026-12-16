# 21. AI System Design
Status: **Partial — architecture + ADRs + shadow mode; full multi-view app planned**
**Concept in simple words:** Design = components, data flow, failure modes, latency/cost trade-offs, and what happens when AI is down (banking must continue).
**LedgerOps connection:** `docs/ARCHITECTURE_AI.md`, ADR set in `docs/adr/`, shadow mode off-by-default, degraded rule fallback, contract tests.
**Exercise:** Draw the flow transaction → rules → shadow AI → analyst from memory; mark the failure points.
**Interview Q1:** Design a fraud scoring system in 5 steps?
**Interview Q2:** Sync vs async scoring trade-off?
