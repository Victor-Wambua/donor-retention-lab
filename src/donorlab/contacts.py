"""Score the current donor file and build the ranked "who to contact this month" list."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .features import FEATURE_COLUMNS, HORIZON_DAYS, build_features
from .model import make_boosting, make_dataset, make_logistic

MIN_CONTRIBUTION = 0.05


def _kes(x: float) -> str:
    return f"KES {x:,.0f}"


def describe_reason(feature: str, row: pd.Series, high: bool) -> str | None:
    """Plain-language reason for one feature, or None when it does not read naturally.

    ``high`` says whether this donor's value is above the donor-file average.
    """
    v = row[feature]
    if feature == "recency_months" and high:
        return f"no gift for {v:.0f} months"
    if feature == "gifts_12m" and not high:
        return (
            "no gift in the last 12 months"
            if v == 0
            else f"only {v:.0f} gift in the last 12 months"
        )
    if feature == "active_months_24m" and not high:
        return f"gave in only {v:.0f} of the last 24 months"
    if feature == "years_given" and not high:
        return f"has given in only {v:.0f} calendar year" + ("" if v == 1 else "s")
    if feature == "tenure_months" and not high:
        return f"donor for only {v:.0f} months"
    if feature == "log_avg_gift" and not high:
        return f"small average gift ({_kes(row['avg_gift'])})"
    if feature == "log_last_gift" and not high:
        return f"small latest gift ({_kes(row['last_amount'])})"
    if feature == "log_amount_24m" and not high:
        return f"only {_kes(row['amount_24m'])} given in the last 24 months"
    if feature == "last_vs_earlier_gifts" and v < 0:
        return f"latest gift {100 * (1 - np.exp(v)):.0f}% below earlier gifts"
    if feature == "monthly_donor_active" and not high and row["is_organisation"] == 0:
        return "not on a monthly gift"
    if feature == "thanks_days_avg" and high:
        return f"thank-you took {v:.0f} days on average"
    if feature == "unthanked_oneoff_gifts" and high:
        return f"{v:.0f} gift(s) with no thank-you recorded"
    if feature.startswith("channel_") and v == 1:
        return f"came in through {feature.removeprefix('channel_').replace('_', ' ')}"
    return None


def top_reasons(lr, x: pd.DataFrame, n: int = 3) -> list[str]:
    """Top-n reasons per row from the logistic model: coefficient times standardised value."""
    imputed = lr.named_steps["impute"].transform(x[FEATURE_COLUMNS])
    scaled = lr.named_steps["scale"].transform(imputed)
    contrib = scaled * lr.named_steps["clf"].coef_[0]
    reasons = []
    for i in range(len(x)):
        row = x.iloc[i]
        order = np.argsort(-contrib[i])
        picked = []
        for j in order:
            if contrib[i, j] < MIN_CONTRIBUTION or len(picked) == 6:
                break
            text = describe_reason(FEATURE_COLUMNS[j], row, high=bool(scaled[i, j] > 0))
            if text:
                picked.append(text)
        if any(t.startswith("no gift for") for t in picked):  # same fact, say it once
            picked = [t for t in picked if not t.startswith("no gift in the last")]
        picked = picked[:n]
        reasons.append("; ".join(picked) if picked else "no single dominant reason")
    return reasons


def score_current(
    gifts: pd.DataFrame,
    donors: pd.DataFrame,
    as_of: pd.Timestamp,
    train_cutoffs: list[pd.Timestamp],
    chosen: str,
    horizon_days: int = HORIZON_DAYS,
) -> pd.DataFrame:
    """Fit on every fully labelled cutoff, then score donors active as of ``as_of``."""
    train = make_dataset(gifts, donors, train_cutoffs, as_of, horizon_days)
    x_train, y_train = train[FEATURE_COLUMNS], train["lapsed"].to_numpy()
    lr = make_logistic().fit(x_train, y_train)
    model = make_boosting().fit(x_train, y_train) if chosen == "Gradient boosting" else lr
    current = build_features(gifts, donors, as_of)
    out = current.copy()
    out["risk_score"] = model.predict_proba(current[FEATURE_COLUMNS])[:, 1]
    out["top_reasons"] = top_reasons(lr, current)
    return out


def build_contact_list(
    scored: pd.DataFrame,
    donors: pd.DataFrame,
    rfm: pd.DataFrame,
    as_of: pd.Timestamp,
    data_source: str,
    top_n: int = 100,
    institutional_cap: int = 20,
    min_risk: float = 0.30,
) -> pd.DataFrame:
    """Rank by expected value at risk: risk score x average yearly giving (last 24 months / 2).

    Corporate and foundation donors are handled by a relationship manager, not a call queue, so
    at most ``institutional_cap`` of them are included; the rest of the list is individuals.
    Donors with a risk score under ``min_risk`` are left out however much they give: a call
    is for someone who might actually leave.
    """
    d = donors.set_index("donor_id")
    out = scored.join(d[["name", "phone", "channel"]])
    out = out.join(rfm.set_index("donor_id")["segment"])
    out["annual_giving_kes"] = (out["amount_24m"] / 2).round().astype(int)
    out["value_at_risk_kes"] = (out["risk_score"] * out["annual_giving_kes"]).round().astype(int)
    out["months_since_last_gift"] = out["recency_months"].round(1)
    out["last_gift_date"] = out["last_gift"].dt.strftime("%Y-%m-%d")
    big = out["annual_giving_kes"] >= out["annual_giving_kes"].quantile(0.90)
    out["suggested_action"] = np.where(
        big,
        "Personal call from a senior officer",
        np.where(
            out["monthly_donor_active"] == 1,
            "Short check-in message about the monthly gift",
            "Call or SMS from the donor-care team",
        ),
    )
    out["risk_score"] = out["risk_score"].round(3)
    out["data_source"] = data_source
    out["donor_type"] = d["donor_type"].reindex(out.index)
    out = out[out["risk_score"] >= min_risk]
    out = out.sort_values(["value_at_risk_kes", "risk_score"], ascending=False).reset_index()
    org = out["donor_type"] == "organisation"
    out = pd.concat([out[org].head(institutional_cap), out[~org].head(top_n - institutional_cap)])
    out = out.sort_values(["value_at_risk_kes", "risk_score"], ascending=False).reset_index(
        drop=True
    )
    out["suggested_action"] = np.where(
        out["donor_type"] == "organisation",
        "Relationship manager to contact the organisation",
        out["suggested_action"],
    )
    out.insert(0, "rank", np.arange(1, len(out) + 1))
    cols = [
        "rank",
        "donor_id",
        "name",
        "phone",
        "risk_score",
        "value_at_risk_kes",
        "annual_giving_kes",
        "months_since_last_gift",
        "last_gift_date",
        "donor_type",
        "channel",
        "segment",
        "top_reasons",
        "suggested_action",
        "data_source",
    ]
    return out[cols].head(top_n)
