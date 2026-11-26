"""RFM segmentation with documented, deterministic scoring.

Window: the last ``window_months`` (default 24) before the as-of date.

* Recency   R = days since the donor's most recent gift.
* Frequency F = number of distinct calendar months with a gift in the window (so a monthly donor
  scores 24 and a donor who gave three times in one month scores 1).
* Monetary  M = total given in the window.

Scoring: each measure is scored 1 to 5 by percentile rank among donors active in the window.
Ties share the same score (``rank(method="max")``), so the result does not depend on row order.
Score = ceil(5 * rank / n). For recency a *more recent* gift scores higher.

Segments (R, F, M scores; FM = mean of F and M scores):

====================  =====================================================================
Lapsed                no gift in the window (not scored)
New                   first gift in the last 12 months
Champions             R >= 4 and FM >= 4
Loyal                 R >= 3 and FM >= 3
At risk               R <= 2 and FM >= 3   (used to give well, gone quiet)
Occasional            R >= 3 and FM < 3
Hibernating           R <= 2 and FM < 3
====================  =====================================================================

Rules are applied top to bottom; the first match wins.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENT_ORDER = ["Champions", "Loyal", "New", "Occasional", "At risk", "Hibernating", "Lapsed"]


def quantile_score(values: pd.Series, bins: int = 5, higher_is_better: bool = True) -> pd.Series:
    """Score 1..bins by percentile rank. Ties share a score."""
    v = values if higher_is_better else -values
    ranks = v.rank(method="max")
    score = np.ceil(bins * ranks / len(v)).clip(1, bins)
    return score.astype(int)


def assign_segment(r: int, f: int, m: int, is_new: bool) -> str:
    fm = (f + m) / 2
    if is_new:
        return "New"
    if r >= 4 and fm >= 4:
        return "Champions"
    if r >= 3 and fm >= 3:
        return "Loyal"
    if r <= 2 and fm >= 3:
        return "At risk"
    if r >= 3:
        return "Occasional"
    return "Hibernating"


def rfm_table(gifts: pd.DataFrame, as_of: pd.Timestamp, window_months: int = 24) -> pd.DataFrame:
    g = gifts[gifts["gift_date"] <= as_of]
    first = g.groupby("donor_id")["gift_date"].min()
    window_start = as_of - pd.DateOffset(months=window_months)
    w = g[g["gift_date"] > window_start]
    agg = w.groupby("donor_id").agg(
        last_gift=("gift_date", "max"),
        frequency=("gift_date", lambda s: s.dt.to_period("M").nunique()),
        monetary=("amount", "sum"),
    )
    agg["recency_days"] = (as_of - agg["last_gift"]).dt.days
    agg["r"] = quantile_score(agg["recency_days"], higher_is_better=False)
    agg["f"] = quantile_score(agg["frequency"])
    agg["m"] = quantile_score(agg["monetary"])
    new_cut = as_of - pd.DateOffset(months=12)
    agg["is_new"] = first.reindex(agg.index) > new_cut
    agg["segment"] = [
        assign_segment(r, f, m, n)
        for r, f, m, n in zip(agg["r"], agg["f"], agg["m"], agg["is_new"], strict=True)
    ]
    lapsed_ids = first.index.difference(agg.index)
    lapsed = pd.DataFrame(
        {"segment": "Lapsed", "frequency": 0, "monetary": 0, "is_new": False}, index=lapsed_ids
    )
    out = pd.concat([agg, lapsed])
    out.index.name = "donor_id"
    return out.reset_index()


def segment_summary(rfm: pd.DataFrame, gifts: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Donors, share of file, last-24-month revenue and share, mean gift per segment."""
    total_rev = rfm["monetary"].sum()
    rows = []
    for seg in SEGMENT_ORDER:
        s = rfm[rfm["segment"] == seg]
        rows.append(
            {
                "segment": seg,
                "donors": len(s),
                "share_of_donors": len(s) / len(rfm),
                "revenue_24m": int(s["monetary"].sum()),
                "share_of_revenue": float(s["monetary"].sum() / total_rev) if total_rev else 0.0,
                "median_recency_days": (
                    float(s["recency_days"].median()) if s["recency_days"].notna().any() else None
                ),
            }
        )
    return pd.DataFrame(rows)
