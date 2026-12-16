# Responsible AI and Privacy (Synthetic)

This is a synthetic teaching document for LedgerOps. It does not claim regulatory compliance.

## Privacy and data minimisation
Use only the data needed for the decision. Redact personally identifiable information such as card numbers, email addresses and phone numbers from analyst notes and assistant answers. Synthetic data is used for development and demonstrations; real customer data must never be copied into a demo system.

## Fairness and bias
A model can learn unfair patterns from historical data. Teams should check error rates across relevant groups where lawful and appropriate, document limitations in a model card, and keep a human decision maker. Features that act as proxies for protected characteristics need careful review.

## Audit and accountability
Every prediction should record the model version, timestamp, score, main reasons and the analyst decision. Audit logs let the bank answer who decided what, when, and based on which model version. Retraining a model does not automatically promote it; a person must approve promotion after validation.
