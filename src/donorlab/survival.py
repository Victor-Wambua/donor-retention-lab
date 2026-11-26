"""Kaplan-Meier survival for monthly (recurring) donors, implemented directly.

Duration = months a donor kept giving monthly, from first to last recurring gift, plus one.
A donor is *censored* (still giving, we do not know when they will stop) when their last
recurring gift is within 62 days of the as-of date. Otherwise they are counted as having stopped.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def kaplan_meier(durations: np.ndarray, observed: np.ndarray) -> pd.DataFrame:
    """Product-limit estimator with Greenwood 95% confidence band.

    ``observed`` is True where the event (cancellation) happened, False where censored.
    Returns columns: time, at_risk, events, survival, ci_low, ci_high.
    """
    d = np.asarray(durations, dtype=float)
    e = np.asarray(observed, dtype=bool)
    if len(d) == 0:
        return pd.DataFrame(columns=["time", "at_risk", "events", "survival", "ci_low", "ci_high"])
    times = np.unique(d[e])
    surv = 1.0
    green = 0.0
    rows = [
        {
            "time": 0.0,
            "at_risk": len(d),
            "events": 0,
            "survival": 1.0,
            "ci_low": 1.0,
            "ci_high": 1.0,
        }
    ]
    for t in times:
        at_risk = int((d >= t).sum())
        events = int(((d == t) & e).sum())
        surv *= 1.0 - events / at_risk
        if at_risk > events:
            green += events / (at_risk * (at_risk - events))
        se = surv * np.sqrt(green)
        rows.append(
            {
                "time": float(t),
                "at_risk": at_risk,
                "events": events,
                "survival": surv,
                "ci_low": max(0.0, surv - 1.96 * se),
                "ci_high": min(1.0, surv + 1.96 * se),
            }
        )
    return pd.DataFrame(rows)


def recurring_durations(
    gifts: pd.DataFrame, donors: pd.DataFrame, as_of: pd.Timestamp
) -> pd.DataFrame:
    """One row per recurring donor: duration in months and whether they stopped."""
    r = gifts[(gifts["is_recurring"]) & (gifts["gift_date"] <= as_of)]
    agg = r.groupby("donor_id").agg(
        first=("gift_date", "min"), last=("gift_date", "max"), typical_amount=("amount", "median")
    )
    months = (agg["last"].dt.year - agg["first"].dt.year) * 12 + (
        agg["last"].dt.month - agg["first"].dt.month
    )
    agg["duration_months"] = months + 1
    agg["stopped"] = agg["last"] < as_of - pd.Timedelta(days=62)
    agg = agg.join(donors.set_index("donor_id")["channel"])
    return agg.reset_index()


def size_band(amount: float) -> str:
    if amount < 500:
        return "under KES 500"
    if amount < 1500:
        return "KES 500 to 1,499"
    return "KES 1,500 and over"


def recurring_survival(gifts: pd.DataFrame, donors: pd.DataFrame, as_of: pd.Timestamp) -> dict:
    dur = recurring_durations(gifts, donors, as_of)
    dur["band"] = dur["typical_amount"].map(size_band)
    curves = {}
    for name, sub in [("All monthly donors", dur)] + [
        (band, s) for band, s in dur.groupby("band", sort=False)
    ]:
        curves[name] = kaplan_meier(sub["duration_months"].to_numpy(), sub["stopped"].to_numpy())

    def at(df: pd.DataFrame, month: int) -> float | None:
        sub = df[df["time"] <= month]
        return float(sub["survival"].iloc[-1]) if len(sub) else None

    allc = curves["All monthly donors"]
    return {
        "donors": len(dur),
        "stopped": int(dur["stopped"].sum()),
        "still_giving": int((~dur["stopped"]).sum()),
        "survival_6m": at(allc, 6),
        "survival_12m": at(allc, 12),
        "survival_24m": at(allc, 24),
        "curves": curves,
    }
