# Data Card — Synthetic LedgerOps Transactions
- **Source:** `ai/data.py:generate_transactions`, deterministic seed 42, n=12,000, 600 accounts, 180 days.
  No real customer data, no external dataset download. Small sample: `ai/data/sample_transactions.csv` (20 rows).
- **Fraud pattern injected:** larger amount vs account norm, night hours, foreign country, new device,
  high-risk merchant (crypto/gift cards/electronics), online channel, balance drain, burst velocity.
  35% of fraud is made to look ordinary and 2% of legit is large/unusual, so classes overlap.
- **Label:** `is_fraud` (~1.7%). Never used as a feature. Forbidden post-transaction fields are listed
  in `ai/data.py:FORBIDDEN_FEATURES` and guarded by a test.
- **Features (20):** log amount, amount/balance, amount vs past median, past 1h/24h velocity,
  hours since previous, hour/night/weekend, account/device age, new device, foreign, online,
  merchant risk (fixed domain prior, not learned from labels), merchant flags.
  History features use strictly earlier transactions only.
- **Split:** time-based 70/15/15. **Limitations:** generator patterns are cleaner than real fraud;
  metrics do not transfer to production. PaySim / Kaggle credit-card data are planned comparisons.
