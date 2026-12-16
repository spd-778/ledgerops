"""Synthetic banking data, validation, leakage-safe features and EDA.

Design rule (say this in an interview): every feature must be knowable
*before* the transaction is decided. History features use only earlier
transactions of the same account (shifted / past windows). The label and
anything that happens after the transaction are forbidden features.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

MERCHANTS = ["grocery", "restaurant", "fuel", "retail", "travel",
             "electronics", "crypto", "gift_cards", "utilities", "pharmacy"]
# Fixed domain prior, NOT learned from labels (learning it from the full
# dataset would leak label information into a feature).
MERCHANT_RISK = {"grocery": 0.05, "restaurant": 0.08, "fuel": 0.10,
                 "retail": 0.20, "travel": 0.35, "electronics": 0.55,
                 "crypto": 0.90, "gift_cards": 0.85, "utilities": 0.04,
                 "pharmacy": 0.06}
CHANNELS = ["pos", "online", "mobile", "atm"]
COUNTRIES = ["CA", "CA", "CA", "CA", "CA", "CA", "CA", "US", "GB", "FR", "NG", "RU"]

FEATURES = [
    "log_amount", "amount_to_balance", "amount_vs_past_median",
    "txn_count_1h_past", "txn_count_24h_past", "amount_sum_24h_past_log",
    "hours_since_prev_log", "hour", "is_night", "is_weekend",
    "account_age_days_log", "device_age_days_log", "is_new_device",
    "is_foreign", "is_online", "merchant_risk",
    "merchant_electronics", "merchant_crypto", "merchant_gift_cards",
    "merchant_travel",
]
FORBIDDEN_FEATURES = {"is_fraud", "balance_after", "fraud_decision",
                      "chargeback", "investigation_outcome", "label"}
REQUIRED_COLUMNS = ["transaction_id", "timestamp", "account_id", "amount",
                    "merchant_category", "channel", "country",
                    "device_age_days", "account_age_days", "balance_before",
                    "is_fraud"]


def generate_transactions(n: int = 12000, n_accounts: int = 600,
                          seed: int = 42, fraud_rate: float = 0.018,
                          days: int = 180) -> pd.DataFrame:
    """Deterministic synthetic transactions with injected fraud patterns.

    Fraud pattern (probabilistic, so classes overlap like real data):
    larger amount vs the account's norm, night hours, foreign country,
    new device, high-risk merchant, online channel, balance drain.
    This is teaching data. Metrics on it are NOT real-world performance.
    """
    rng = np.random.default_rng(seed)
    typical = rng.lognormal(mean=4.2, sigma=0.7, size=n_accounts)  # ~CAD 67 median
    account_age = rng.integers(30, 3000, size=n_accounts)
    balance0 = rng.lognormal(mean=8.3, sigma=0.9, size=n_accounts)
    start = pd.Timestamp("2026-01-01")
    rows = []
    fraud_flags = rng.random(n) < fraud_rate
    # Accounts targeted by fraud get bursts: reuse a small pool for fraud rows
    fraud_accounts = rng.choice(n_accounts, size=max(20, n_accounts // 12), replace=False)
    for i in range(n):
        is_fraud = bool(fraud_flags[i])
        acct = int(rng.choice(fraud_accounts)) if is_fraud else int(rng.integers(n_accounts))
        # fraud timestamps cluster: bursts within the same days
        if is_fraud:
            day = float(rng.choice(rng.integers(0, days, size=40)) + rng.random() * 0.9)
            hour = int(rng.choice([0, 1, 2, 3, 4, 23, 22, 14, 15]))
            amount = float(typical[acct] * rng.lognormal(mean=2.0, sigma=0.9))
            merchant = str(rng.choice(MERCHANTS, p=[.04, .04, .03, .14, .10, .25, .18, .15, .03, .04]))
            channel = str(rng.choice(CHANNELS, p=[.15, .55, .25, .05]))
            country = str(rng.choice(COUNTRIES, p=[.34, 0, 0, 0, 0, 0, 0, .16, .10, .08, .18, .14]))
            device_age = int(rng.choice([0, 0, 1, 2, 5, 30, 200]))
            drain = rng.uniform(0.3, 0.95)
            balance = max(amount / max(drain, 0.05), amount * 1.01)
            if rng.random() < 0.35:  # some fraud looks ordinary (overlap)
                amount = float(typical[acct] * rng.lognormal(0.3, 0.7))
                merchant = str(rng.choice(MERCHANTS))
                country = "CA"; device_age = int(rng.integers(60, 900)); hour = int(rng.integers(7, 22))
        else:
            day = float(rng.random() * days)
            hour = int(np.clip(rng.normal(13.5, 3.6), 0, 23))
            amount = float(typical[acct] * rng.lognormal(0, 0.75))
            merchant = str(rng.choice(MERCHANTS, p=[.24, .16, .10, .16, .05, .06, .01, .02, .12, .08]))
            channel = str(rng.choice(CHANNELS, p=[.45, .22, .25, .08]))
            country = str(rng.choice(COUNTRIES))
            device_age = int(rng.integers(30, 1200)) if rng.random() > 0.04 else int(rng.integers(0, 3))
            balance = float(balance0[acct] * rng.lognormal(0, 0.25))
            if rng.random() < 0.02:  # legit large purchase (false-positive bait)
                amount *= rng.uniform(8, 30); merchant = str(rng.choice(["travel", "electronics", "retail"]))
        ts = start + pd.Timedelta(days=day, hours=hour, minutes=int(rng.integers(0, 60)))
        rows.append({
            "transaction_id": f"SYN-{i:06d}", "timestamp": ts,
            "account_id": f"ACC-SYN-{acct:04d}",
            "amount": round(max(amount, 1.0), 2),
            "merchant_category": merchant, "channel": channel, "country": country,
            "device_age_days": device_age,
            "account_age_days": int(account_age[acct] + day),
            "balance_before": round(max(balance, amount * 1.01), 2),
            "is_fraud": int(is_fraud),
        })
    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    return df


def validate_transactions(df: pd.DataFrame) -> dict:
    """Data-quality checks. Returns a report; raises on hard failures."""
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"missing required columns: {missing_cols}")
    report = {
        "rows": int(len(df)),
        "duplicate_transaction_ids": int(df["transaction_id"].duplicated().sum()),
        "null_cells": int(df[REQUIRED_COLUMNS].isna().sum().sum()),
        "non_positive_amounts": int((df["amount"] <= 0).sum()),
        "unknown_merchants": sorted(set(df["merchant_category"]) - set(MERCHANTS)),
        "fraud_rows": int(df["is_fraud"].sum()),
        "fraud_rate": float(df["is_fraud"].mean()),
        "time_range": [str(df["timestamp"].min()), str(df["timestamp"].max())],
    }
    if report["duplicate_transaction_ids"] or report["non_positive_amounts"]:
        raise ValueError(f"data quality hard failure: {report}")
    return report


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"])
    out = out.drop_duplicates(subset="transaction_id")
    out = out[out["amount"] > 0]
    out["merchant_category"] = out["merchant_category"].str.lower().str.strip()
    out["country"] = out["country"].str.upper().str.strip()
    return out.sort_values(["account_id", "timestamp"]).reset_index(drop=True)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Leakage-safe features: history uses strictly earlier transactions."""
    df = clean_transactions(df)
    g = df.groupby("account_id", sort=False)
    past_median = g["amount"].transform(lambda s: s.shift(1).expanding().median())
    prev_ts = g["timestamp"].shift(1)
    hours_since = (df["timestamp"] - prev_ts).dt.total_seconds() / 3600.0
    # past-window counts: for each row count same-account rows in (t-24h, t)
    counts_1h, counts_24h, sums_24h = [], [], []
    for _, grp in df.groupby("account_id", sort=False):
        times = grp["timestamp"].values.astype("datetime64[s]").astype(float)
        amounts = grp["amount"].values
        for idx in range(len(grp)):
            past = times[:idx]
            counts_1h.append(int(((times[idx] - past) <= 3600).sum()))
            mask = (times[idx] - past) <= 86400
            counts_24h.append(int(mask.sum()))
            sums_24h.append(float(amounts[:idx][mask].sum()))
    # groupby preserves within-group order but not global row order; rebuild
    order = df.groupby("account_id", sort=False).indices
    c1 = np.zeros(len(df)); c24 = np.zeros(len(df)); s24 = np.zeros(len(df))
    pos = 0
    for idxs in order.values():
        k = len(idxs)
        c1[idxs] = counts_1h[pos:pos + k]; c24[idxs] = counts_24h[pos:pos + k]
        s24[idxs] = sums_24h[pos:pos + k]; pos += k
    feats = pd.DataFrame(index=df.index)
    feats["log_amount"] = np.log1p(df["amount"])
    feats["amount_to_balance"] = df["amount"] / df["balance_before"].clip(lower=1)
    feats["amount_vs_past_median"] = (df["amount"] / past_median).fillna(1.0).clip(0, 100)
    feats["txn_count_1h_past"] = c1
    feats["txn_count_24h_past"] = c24
    feats["amount_sum_24h_past_log"] = np.log1p(s24)
    feats["hours_since_prev_log"] = np.log1p(hours_since.fillna(24 * 30).clip(lower=0))
    feats["hour"] = df["timestamp"].dt.hour
    feats["is_night"] = ((feats["hour"] <= 4) | (feats["hour"] >= 23)).astype(int)
    feats["is_weekend"] = (df["timestamp"].dt.day_of_week >= 5).astype(int)
    feats["account_age_days_log"] = np.log1p(df["account_age_days"])
    feats["device_age_days_log"] = np.log1p(df["device_age_days"])
    feats["is_new_device"] = (df["device_age_days"] <= 2).astype(int)
    feats["is_foreign"] = (df["country"] != "CA").astype(int)
    feats["is_online"] = (df["channel"] == "online").astype(int)
    feats["merchant_risk"] = df["merchant_category"].map(MERCHANT_RISK).fillna(0.3)
    for m in ["electronics", "crypto", "gift_cards", "travel"]:
        feats[f"merchant_{m}"] = (df["merchant_category"] == m).astype(int)
    assert list(feats.columns) == FEATURES
    assert not (set(FEATURES) & FORBIDDEN_FEATURES)
    out = pd.concat([df[["transaction_id", "timestamp", "account_id", "amount", "is_fraud"]],
                     feats], axis=1)
    return out.sort_values("timestamp").reset_index(drop=True)


def features_from_single(amount: float, balance_before: float, hour: int,
                         account_age_days: int, device_age_days: int,
                         country: str, channel: str, merchant_category: str,
                         past_median_amount: float | None = None,
                         txn_count_1h_past: int = 0, txn_count_24h_past: int = 0,
                         amount_sum_24h_past: float = 0.0,
                         hours_since_prev: float = 72.0,
                         is_weekend: int = 0) -> dict:
    """Same feature definitions for one live transaction (API path)."""
    merchant = merchant_category.lower()
    return {
        "log_amount": float(np.log1p(amount)),
        "amount_to_balance": amount / max(balance_before, 1.0),
        "amount_vs_past_median": float(np.clip(amount / past_median_amount, 0, 100))
        if past_median_amount else 1.0,
        "txn_count_1h_past": txn_count_1h_past,
        "txn_count_24h_past": txn_count_24h_past,
        "amount_sum_24h_past_log": float(np.log1p(amount_sum_24h_past)),
        "hours_since_prev_log": float(np.log1p(max(hours_since_prev, 0))),
        "hour": hour, "is_night": int(hour <= 4 or hour >= 23),
        "is_weekend": is_weekend,
        "account_age_days_log": float(np.log1p(account_age_days)),
        "device_age_days_log": float(np.log1p(device_age_days)),
        "is_new_device": int(device_age_days <= 2),
        "is_foreign": int(country.upper() != "CA"),
        "is_online": int(channel.lower() == "online"),
        "merchant_risk": MERCHANT_RISK.get(merchant, 0.3),
        "merchant_electronics": int(merchant == "electronics"),
        "merchant_crypto": int(merchant == "crypto"),
        "merchant_gift_cards": int(merchant == "gift_cards"),
        "merchant_travel": int(merchant == "travel"),
    }


def time_based_split(feat: pd.DataFrame, train_frac=0.70, val_frac=0.15):
    """Split by time order: train < validation < test. Never shuffle."""
    feat = feat.sort_values("timestamp").reset_index(drop=True)
    n = len(feat); i, j = int(n * train_frac), int(n * (train_frac + val_frac))
    train, val, test = feat.iloc[:i], feat.iloc[i:j], feat.iloc[j:]
    assert train["timestamp"].max() <= val["timestamp"].min()
    assert val["timestamp"].max() <= test["timestamp"].min()
    return train, val, test


def eda_summary(raw: pd.DataFrame, feat: pd.DataFrame) -> dict:
    fraud, legit = raw[raw.is_fraud == 1], raw[raw.is_fraud == 0]
    mw = stats.mannwhitneyu(fraud["amount"], legit["amount"], alternative="greater")
    corr = feat[FEATURES + ["is_fraud"]].corr(numeric_only=True)["is_fraud"].drop("is_fraud")
    return {
        "rows": int(len(raw)), "accounts": int(raw.account_id.nunique()),
        "fraud_rows": int(len(fraud)), "fraud_rate": float(raw.is_fraud.mean()),
        "amount_overall": {k: float(v) for k, v in raw.amount.describe().items()},
        "amount_median_legit": float(legit.amount.median()),
        "amount_median_fraud": float(fraud.amount.median()),
        "amount_mean_legit": float(legit.amount.mean()),
        "amount_mean_fraud": float(fraud.amount.mean()),
        "mann_whitney_amount_fraud_greater": {"U": float(mw.statistic), "p_value": float(mw.pvalue)},
        "night_rate_legit": float(((legit.timestamp.dt.hour <= 4)).mean()),
        "night_rate_fraud": float(((fraud.timestamp.dt.hour <= 4)).mean()),
        "foreign_rate_legit": float((legit.country != "CA").mean()),
        "foreign_rate_fraud": float((fraud.country != "CA").mean()),
        "top_feature_correlations_with_label": {
            k: float(v) for k, v in corr.reindex(corr.abs().sort_values(ascending=False).index).head(8).items()},
        "note": "Synthetic data. Correlations describe the generator, not real banking.",
    }


def dataset_fingerprint(df: pd.DataFrame) -> str:
    return hashlib.sha256(pd.util.hash_pandas_object(df, index=True).values.tobytes()).hexdigest()[:16]


def save_json(obj, path: str | Path) -> None:
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n")
