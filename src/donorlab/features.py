"""Point-in-time features and labels for the lapse-risk model.

The rule that matters: **a feature computed "as of cutoff T" may only use information that
existed on T.** Two places where that is easy to get wrong, both handled here:

1. Gifts dated after T are dropped before anything is computed.
2. An acknowledgement (thank-you) date after T is treated as *not yet known*, even though the
   gift it belongs to is before T. A CRM export taken later shows the thank-you date; on T the
   donor was still waiting.

Label: ``lapsed = 1`` if the donor makes **no** gift in the 365 days after T.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .schema import CHANNELS

DAYS_PER_MONTH = 30.4375
HORIZON_DAYS = 365
ACTIVE_MONTHS = 24
CHANNEL_COLUMNS = [f"channel_{c}" for c in [*CHANNELS, "other"]]

FEATURE_COLUMNS = [
    "recency_months",
    "gifts_12m",
    "active_months_24m",
    "years_given",
    "tenure_months",
    "log_avg_gift",
    "log_last_gift",
    "log_amount_24m",
    "last_vs_earlier_gifts",
    "monthly_donor_active",
    "thanks_days_avg",
    "unthanked_oneoff_gifts",
    "is_organisation",
    *CHANNEL_COLUMNS,
]

FEATURE_LABELS = {
    "recency_months": "Months since last gift",
    "gifts_12m": "Gifts in the last 12 months",
    "active_months_24m": "Months with a gift in the last 24",
    "years_given": "Calendar years with a gift",
    "tenure_months": "Months since first gift",
    "log_avg_gift": "Average gift size (log)",
    "log_last_gift": "Latest gift size (log)",
    "log_amount_24m": "Total given in last 24 months (log)",
    "last_vs_earlier_gifts": "Latest gift vs earlier gifts (log ratio)",
    "monthly_donor_active": "Active monthly donor",
    "thanks_days_avg": "Days to thank-you (average)",
    "unthanked_oneoff_gifts": "Gifts not yet acknowledged",
    "is_organisation": "Corporate or foundation donor",
    **{f"channel_{c}": f"Acquired via {c.replace('_', ' ')}" for c in [*CHANNELS, "other"]},
}


class LeakageError(RuntimeError):
    """Raised when a split or a feature would use information from the future."""


def _empty_frame(cutoff: pd.Timestamp) -> pd.DataFrame:
    return pd.DataFrame(columns=FEATURE_COLUMNS, index=pd.Index([], name="donor_id"))


def build_features(
    gifts: pd.DataFrame,
    donors: pd.DataFrame,
    cutoff: pd.Timestamp | str,
    active_months: int = ACTIVE_MONTHS,
) -> pd.DataFrame:
    """Features for every donor active (gave within ``active_months``) as of ``cutoff``."""
    cutoff = pd.Timestamp(cutoff)
    g = gifts[gifts["gift_date"] <= cutoff].copy()
    if g.empty:
        return _empty_frame(cutoff)
    ack = g["acknowledged_date"].where(g["acknowledged_date"] <= cutoff)  # not known before T
    g["ack_days"] = (ack - g["gift_date"]).dt.days
    g["days_ago"] = (cutoff - g["gift_date"]).dt.days
    g = g.sort_values(["donor_id", "gift_date", "gift_id"])
    g["month"] = g["gift_date"].dt.to_period("M")
    g["year"] = g["gift_date"].dt.year

    in12 = g["days_ago"] < 365
    in24 = g["days_ago"] < round(active_months * DAYS_PER_MONTH)
    oneoff24 = in24 & ~g["is_recurring"]

    by = g.groupby("donor_id")
    feat = pd.DataFrame(
        {
            "last_gift": by["gift_date"].max(),
            "first_gift": by["gift_date"].min(),
            "n_gifts": by.size(),
            "total": by["amount"].sum(),
            "last_amount": by["amount"].last(),
            "years_given": by["year"].nunique(),
        }
    )
    feat["gifts_12m"] = g[in12].groupby("donor_id").size().reindex(feat.index).fillna(0)
    feat["amount_24m"] = g[in24].groupby("donor_id")["amount"].sum().reindex(feat.index).fillna(0)
    feat["active_months_24m"] = (
        g[in24].groupby("donor_id")["month"].nunique().reindex(feat.index).fillna(0)
    )
    recent_rec = g[g["is_recurring"] & (g["days_ago"] <= 45)].groupby("donor_id").size()
    feat["monthly_donor_active"] = feat.index.isin(recent_rec.index).astype(float)
    feat["thanks_days_avg"] = (
        g[oneoff24 & g["ack_days"].notna()]
        .groupby("donor_id")["ack_days"]
        .mean()
        .reindex(feat.index)
    )
    unthanked = g[oneoff24 & g["ack_days"].isna() & (g["days_ago"] >= 45)]
    feat["unthanked_oneoff_gifts"] = (
        unthanked.groupby("donor_id").size().reindex(feat.index).fillna(0)
    )

    feat["recency_months"] = (cutoff - feat["last_gift"]).dt.days / DAYS_PER_MONTH
    feat["tenure_months"] = (cutoff - feat["first_gift"]).dt.days / DAYS_PER_MONTH
    feat["avg_gift"] = feat["total"] / feat["n_gifts"]
    earlier_mean = (feat["total"] - feat["last_amount"]) / (feat["n_gifts"] - 1).replace(0, np.nan)
    feat["last_vs_earlier_gifts"] = np.log(feat["last_amount"] / earlier_mean).fillna(0.0)
    feat["log_avg_gift"] = np.log1p(feat["avg_gift"])
    feat["log_last_gift"] = np.log1p(feat["last_amount"])
    feat["log_amount_24m"] = np.log1p(feat["amount_24m"])

    d = donors.set_index("donor_id").reindex(feat.index)
    feat["is_organisation"] = (d["donor_type"] == "organisation").astype(float)
    channel = d["channel"].where(d["channel"].isin(CHANNELS), "other")
    for c in [*CHANNELS, "other"]:
        feat[f"channel_{c}"] = (channel == c).astype(float)

    active = feat["recency_months"] <= active_months
    keep = [*FEATURE_COLUMNS, "last_gift", "avg_gift", "amount_24m", "last_amount"]
    out = feat.loc[active, keep].astype({c: float for c in FEATURE_COLUMNS})
    out.index.name = "donor_id"
    return out.sort_index()


def build_labels(
    gifts: pd.DataFrame,
    donor_ids: pd.Index,
    cutoff: pd.Timestamp | str,
    data_end: pd.Timestamp | str,
    horizon_days: int = HORIZON_DAYS,
) -> pd.Series:
    """1 if the donor made no gift in (cutoff, cutoff + horizon_days], else 0.

    ``data_end`` is the date the extract was taken; the label window must close on or before it,
    otherwise "no gift yet" would be mistaken for "lapsed".
    """
    cutoff = pd.Timestamp(cutoff)
    end = cutoff + pd.Timedelta(days=horizon_days)
    if pd.Timestamp(data_end) < end:
        raise ValueError(
            f"not enough follow-up: data ends {pd.Timestamp(data_end).date()} but the label "
            f"window for cutoff {cutoff.date()} runs to {end.date()}"
        )
    window = gifts[(gifts["gift_date"] > cutoff) & (gifts["gift_date"] <= end)]
    gave = set(window["donor_id"])
    return pd.Series(
        [0 if d in gave else 1 for d in donor_ids], index=donor_ids, name="lapsed", dtype=int
    )


def check_split(
    train_cutoffs: list[pd.Timestamp], eval_cutoff: pd.Timestamp, horizon_days: int = HORIZON_DAYS
) -> None:
    """Training label windows must close on or before the evaluation cutoff.

    Otherwise the model is trained on outcomes that happen *after* the date it is being asked
    to predict from, which is leakage.
    """
    for t in train_cutoffs:
        if t + pd.Timedelta(days=horizon_days) > eval_cutoff:
            raise LeakageError(
                f"training cutoff {t.date()} has a label window ending "
                f"{(t + pd.Timedelta(days=horizon_days)).date()}, after the evaluation cutoff "
                f"{eval_cutoff.date()}"
            )
    if any(t >= eval_cutoff for t in train_cutoffs):
        raise LeakageError("every training cutoff must be earlier than the evaluation cutoff")


def assert_no_future_information(
    gifts: pd.DataFrame, donors: pd.DataFrame, cutoff: pd.Timestamp | str
) -> None:
    """Prove ``build_features`` ignores the future: scramble it and the features must not move.

    The scrambled copy (a) multiplies every post-cutoff gift by 7 and drops half of them, and
    (b) moves any acknowledgement that falls after the cutoff to a different later date.
    """
    cutoff = pd.Timestamp(cutoff)
    scrambled = gifts.copy()
    future = scrambled["gift_date"] > cutoff
    scrambled.loc[future, "amount"] = scrambled.loc[future, "amount"] * 7
    drop = future & (np.arange(len(scrambled)) % 2 == 0)
    scrambled = scrambled[~drop]
    late_ack = scrambled["acknowledged_date"] > cutoff
    scrambled.loc[late_ack, "acknowledged_date"] = cutoff + pd.Timedelta(days=400)
    a = build_features(gifts, donors, cutoff)
    b = build_features(scrambled, donors, cutoff)
    try:
        pd.testing.assert_frame_equal(a, b)
    except AssertionError as exc:
        raise LeakageError(
            f"features at {cutoff.date()} changed when the future changed: {exc}"
        ) from exc
