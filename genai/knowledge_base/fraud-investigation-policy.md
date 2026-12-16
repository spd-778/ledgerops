# Fraud Investigation Policy (Synthetic)

This is a synthetic teaching document for LedgerOps. It is not a real bank policy and contains no customer data.

## When a transaction is flagged
A flagged transaction goes to a human analyst review queue. The model risk score is decision support only. The analyst checks the amount compared with the customer's usual spending, the merchant category, the device, the country, and recent transaction velocity before deciding. No experimental model may independently approve or reject a real financial transaction.

## Investigation steps
First confirm whether the customer recognises the transaction. Then review recent transactions for a burst pattern, such as many small transactions followed by a large one. Check whether the device is new and whether the country differs from the customer's home country. Document every step in the case notes with timestamps.

## Escalation
Escalate to a senior analyst when the amount is large, when several accounts show the same pattern, or when the customer reports they did not make the transaction. Escalation does not mean the transaction is confirmed fraud; it means a human with more authority must review it.
