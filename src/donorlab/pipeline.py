"""End-to-end analysis: gifts + donors in, numbers and tables out."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import __version__
from .contacts import build_contact_list, score_current
from .model import run_model_evaluation
from .retention import cohort_triangle, lybunt_sybunt, retention_by_year
from .rfm import rfm_table, segment_summary
from .schema import DataValidationError, validate_donors, validate_gifts
from .survival import recurring_survival
from .value import channel_summary, concentration, monthly_seasonality

MIN_COMPLETE_YEARS = 4


def _clean(obj):
    """Make nested results JSON-safe (numpy scalars, NaN, Timestamps)."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, list | tuple):
        return [_clean(v) for v in obj]
    if isinstance(obj, pd.DataFrame):
        return _clean(obj.to_dict("records"))
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating | float):
        return None if np.isnan(obj) else float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, pd.Timestamp):
        return str(obj.date())
    if obj is pd.NaT:
        return None
    return obj


def infer_as_of(gifts: pd.DataFrame) -> pd.Timestamp:
    last = gifts["gift_date"].max()
    if last.month == 12:
        return pd.Timestamp(year=last.year, month=12, day=31)
    return last


def run_analysis(
    donors: pd.DataFrame,
    gifts: pd.DataFrame,
    *,
    synthetic: bool,
    source: str,
    as_of: pd.Timestamp | str | None = None,
    top_n: int = 100,
) -> tuple[dict, dict[str, pd.DataFrame]]:
    """Run every analysis. Returns ``(analysis_dict, tables)``.

    ``as_of`` is the extract date. When omitted it is inferred: if the latest gift is in
    December the year is treated as complete (as_of = 31 Dec); otherwise as_of is the latest gift.
    """
    gifts = validate_gifts(gifts)
    donors = validate_donors(donors, gifts)
    data_end = infer_as_of(gifts) if as_of is None else pd.Timestamp(as_of)
    gifts = gifts[gifts["gift_date"] <= data_end]
    complete = data_end >= pd.Timestamp(year=data_end.year, month=12, day=31)
    last_year = data_end.year if complete else data_end.year - 1
    first_year = int(gifts["gift_date"].min().year)
    if last_year - first_year + 1 < MIN_COMPLETE_YEARS:
        raise DataValidationError(
            f"need at least {MIN_COMPLETE_YEARS} complete calendar years of gifts, "
            f"found {last_year - first_year + 1}"
        )
    year_end = pd.Timestamp(year=last_year, month=12, day=31)
    annual = gifts[gifts["gift_date"] <= year_end]

    retention = retention_by_year(annual)
    cohorts = cohort_triangle(annual)
    channels = channel_summary(donors, annual, year_end)
    conc = concentration(annual, pd.Timestamp(year=last_year, month=1, day=1), year_end)
    conc_all = concentration(annual, annual["gift_date"].min(), year_end)
    season = monthly_seasonality(annual)
    surv = recurring_survival(annual, donors, year_end)
    ly = lybunt_sybunt(annual, year_end)
    rfm = rfm_table(gifts, data_end)
    segments = segment_summary(rfm, gifts, data_end)

    train_cutoffs = [
        pd.Timestamp(year=last_year - 3, month=12, day=31),
        pd.Timestamp(year=last_year - 2, month=12, day=31),
    ]
    eval_cutoff = pd.Timestamp(year=last_year - 1, month=12, day=31)
    run = run_model_evaluation(annual, donors, train_cutoffs, eval_cutoff, year_end)
    scored = score_current(gifts, donors, data_end, [*train_cutoffs, eval_cutoff], run.chosen)
    contact = build_contact_list(
        scored, donors, rfm, data_end, "synthetic" if synthetic else source, top_n
    )

    cur = retention[retention["year"] == last_year].iloc[0]
    ranked = scored.sort_values("risk_score", ascending=False)
    kpis = {
        "year": int(last_year),
        "revenue": int(cur["revenue"]),
        "revenue_prev": int(retention[retention["year"] == last_year - 1]["revenue"].iloc[0]),
        "donors": int(cur["donors"]),
        "donors_prev": int(retention[retention["year"] == last_year - 1]["donors"].iloc[0]),
        "retention": cur["retention"],
        "retention_new": cur["retention_new"],
        "retention_repeat": cur["retention_repeat"],
        "top10_share": conc["top_10pct_share"],
        "recurring_revenue_share": float(
            annual[(annual["gift_date"].dt.year == last_year) & annual["is_recurring"]][
                "amount"
            ].sum()
            / cur["revenue"]
        ),
        "mean_retention_all_years": float(retention["retention"].dropna().mean()),
        "active_donors_scored": len(scored),
        "expected_lapses_next_12m": float(scored["risk_score"].sum()),
    }
    analysis = {
        "meta": {
            "synthetic": synthetic,
            "source": source,
            "version": __version__,
            "data_start": str(gifts["gift_date"].min().date()),
            "data_end": str(data_end.date()),
            "last_complete_year": int(last_year),
            "donors": len(donors),
            "gifts": len(gifts),
            "currency": "KES",
        },
        "kpis": kpis,
        "retention": retention,
        "cohorts": cohorts.reset_index(),
        "channels": channels,
        "concentration": conc,
        "concentration_all_time": conc_all,
        "seasonality": season,
        "survival": {
            **{k: v for k, v in surv.items() if k != "curves"},
            "curves": {name: df for name, df in surv["curves"].items()},
        },
        "lybunt": {
            "lybunt": int((ly["list"] == "LYBUNT").sum()),
            "sybunt": int((ly["list"] == "SYBUNT").sum()),
            "lybunt_giving": int(ly.loc[ly["list"] == "LYBUNT", "lifetime_giving"].sum()),
        },
        "segments": segments,
        "model": {
            "setup": run.setup,
            "chosen": run.chosen,
            "n_train": run.n_train,
            "n_eval": run.n_eval,
            "base_rate_train": run.base_rate_train,
            "base_rate_eval": run.base_rate_eval,
            "results": run.results,
            "coefficients": run.coefficients,
            "importance": run.importance,
            "value_capture": run.value_capture,
            "oneoff_auc": run.oneoff_auc,
        },
        "contact_preview": contact.head(15),
        "risk_distribution": {
            "top10_mean_risk": float(ranked["risk_score"].head(max(1, len(ranked) // 10)).mean()),
            "overall_mean_risk": float(ranked["risk_score"].mean()),
        },
    }
    tables = {
        "contact_list": contact,
        "lapse_scores": scored.assign(donor_id=scored.index)[
            ["donor_id", "risk_score", "top_reasons"]
        ]
        .sort_values("risk_score", ascending=False)
        .reset_index(drop=True),
        "lybunt_sybunt": ly,
        "rfm_segments": rfm,
    }
    return _clean(analysis), tables


def write_outputs(analysis: dict, tables: dict[str, pd.DataFrame], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    p = out_dir / "analysis.json"
    p.write_text(json.dumps(analysis, indent=1) + "\n")
    written.append(p)
    for name, df in tables.items():
        p = out_dir / f"{name}.csv"
        df.to_csv(p, index=False, date_format="%Y-%m-%d")
        written.append(p)
    return written
