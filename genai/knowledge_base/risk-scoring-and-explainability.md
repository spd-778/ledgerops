# Risk Scoring and Explainability (Synthetic)

This is a synthetic teaching document for LedgerOps.

## What a risk score means
A fraud risk score is an estimated probability that a transaction looks like past fraud patterns. A score of 0.80 does not prove fraud. It means the transaction is unusual enough that a human should look at it. Thresholds balance catching fraud against bothering good customers with false alarms.

## Explaining a prediction
Analysts should see the main contributing features, for example a new device, a foreign country, an amount far above the customer's past median, or high transaction velocity in the last hour. SHAP values show how much each feature pushed the score up or down for one transaction. Explanations describe the model, not the customer's intent.

## Human in the loop
The analyst makes the final decision. If the analyst disagrees with the model, they record the reason. Those disagreement records are valuable for improving the model later and for model risk management.
