"""Channel value, concentration and headline KPIs."""

from __future__ import annotations

import numpy as np
import pandas as pd


def channel_summary(donors: pd.DataFrame, gifts: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Per acquisition channel: donors, gift size, 24-month value and year-one retention.

    ``value_24m`` is the mean amount a donor gave in their first 24 months, over donors whose
    first gift is at least 24 months before ``as_of`` (so every donor had the same time to give).
    ``year_one_retention`` is the share of donors who gave in the calendar year after their first
    gift year, over cohorts whose next year is complete.
    """
    g = gifts[gifts["gift_date"] <= as_of].merge(donors[["donor_id", "channel"]], on="donor_id")
    first = g.groupby("donor_id")["gift_date"].min().rename("first_gift")
    g = g.join(first, on="donor_id")
    last_year = (
        as_of.year if as_of >= pd.Timestamp(year=as_of.year, month=12, day=31) else as_of.year - 1
    )
    rows = []
    for channel, cg in g.groupby("channel", sort=True):
        d_ids = cg["donor_id"].unique()
        f = first.reindex(d_ids)
        mature = f[f <= as_of - pd.DateOffset(months=24)].index
        within = cg[
            cg["donor_id"].isin(mature)
            & (cg["gift_date"] < cg["first_gift"] + pd.DateOffset(months=24))
        ]
        value_24m = within.groupby("donor_id")["amount"].sum().reindex(mature).fillna(0)
        fy = f.dt.year
        elig = fy[fy < last_year].index
        years_by_donor = cg.groupby("donor_id")["gift_date"].apply(lambda s: set(s.dt.year))
        ret = [(int(fy[d]) + 1) in years_by_donor[d] for d in elig]
        rows.append(
            {
                "channel": channel,
                "donors": len(d_ids),
                "mean_gift": float(cg["amount"].mean()),
                "median_gift": float(cg["amount"].median()),
                "revenue": int(cg["amount"].sum()),
                "recurring_share_of_donors": float(
                    cg.groupby("donor_id")["is_recurring"].any().mean()
                ),
                "value_24m": float(value_24m.mean()) if len(value_24m) else None,
                "year_one_retention": float(np.mean(ret)) if ret else None,
            }
        )
    out = pd.DataFrame(rows)
    out["share_of_revenue"] = out["revenue"] / out["revenue"].sum()
    return out


def concentration(gifts: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """How concentrated giving is within [start, end]."""
    g = gifts[(gifts["gift_date"] >= start) & (gifts["gift_date"] <= end)]
    per_donor = g.groupby("donor_id")["amount"].sum().sort_values(ascending=False).to_numpy()
    total = per_donor.sum()
    n = len(per_donor)

    def top_share(frac: float) -> float:
        k = max(1, int(np.ceil(n * frac)))
        return float(per_donor[:k].sum() / total)

    cum = np.cumsum(per_donor) / total
    decile_edges = [int(np.ceil(n * d / 10)) for d in range(1, 11)]
    prev = 0.0
    decile_share = []
    for e in decile_edges:
        c = float(cum[e - 1])
        decile_share.append(c - prev)
        prev = c
    return {
        "donors": int(n),
        "revenue": int(total),
        "top_1pct_share": top_share(0.01),
        "top_10pct_share": top_share(0.10),
        "top_20pct_share": top_share(0.20),
        "donors_for_half_of_revenue": int(np.searchsorted(cum, 0.5) + 1),
        "decile_share": decile_share,
    }


def monthly_seasonality(gifts: pd.DataFrame) -> pd.DataFrame:
    """Average share of a year's revenue falling in each calendar month, all complete years."""
    g = gifts.assign(year=gifts["gift_date"].dt.year, month=gifts["gift_date"].dt.month)
    by = g.groupby(["year", "month"])["amount"].sum().unstack(fill_value=0)
    by = by[by.sum(axis=1) > 0]
    share = by.div(by.sum(axis=1), axis=0).mean()
    return pd.DataFrame({"month": share.index.astype(int), "share_of_year": share.to_numpy()})
