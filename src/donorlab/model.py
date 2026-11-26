"""Lapse-risk model: time-based split, two models, honest evaluation.

Setup (defaults): features as of 31 Dec 2022 and 31 Dec 2023, label = no gift in the following 12
months (stacked for training). Evaluation: features as of 31 Dec 2024, label = no gift during 2025.
Training label windows close on or before the evaluation cutoff (``check_split`` enforces it).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import (
    FEATURE_COLUMNS,
    FEATURE_LABELS,
    HORIZON_DAYS,
    assert_no_future_information,
    build_features,
    build_labels,
    check_split,
)

SEED = 7


def make_logistic() -> Pipeline:
    return Pipeline(
        [
            ("impute", SimpleImputer(strategy="median", add_indicator=False)),
            ("scale", StandardScaler()),
            ("clf", LogisticRegression(C=0.5, max_iter=2000)),
        ]
    )


def make_boosting() -> Pipeline:
    return Pipeline(
        [
            (
                "clf",
                HistGradientBoostingClassifier(
                    max_iter=150,
                    learning_rate=0.05,
                    max_depth=3,
                    min_samples_leaf=40,
                    l2_regularization=1.0,
                    random_state=SEED,
                ),
            )
        ]
    )


def make_dataset(
    gifts: pd.DataFrame,
    donors: pd.DataFrame,
    cutoffs: list[pd.Timestamp],
    data_end: pd.Timestamp,
    horizon_days: int = HORIZON_DAYS,
) -> pd.DataFrame:
    """Stack feature rows (with labels) for each cutoff. Index = (cutoff, donor_id)."""
    parts = []
    for cutoff in cutoffs:
        x = build_features(gifts, donors, cutoff)
        y = build_labels(gifts, x.index, cutoff, data_end, horizon_days)
        part = x.assign(lapsed=y, cutoff=pd.Timestamp(cutoff))
        parts.append(part)
    return pd.concat(parts).set_index("cutoff", append=True).reorder_levels(["cutoff", "donor_id"])


def gains_table(y: np.ndarray, score: np.ndarray, steps: int = 20) -> pd.DataFrame:
    """Cumulative share of lapses captured when contacting the top x% by score."""
    order = np.argsort(-score, kind="stable")
    y_sorted = np.asarray(y)[order]
    n = len(y_sorted)
    total = y_sorted.sum()
    cum = np.cumsum(y_sorted)
    rows = []
    for i in range(0, steps + 1):
        frac = i / steps
        k = round(n * frac)
        captured = cum[k - 1] / total if k else 0.0
        rows.append(
            {
                "contacted_share": frac,
                "captured_share": float(captured),
                "lift": float(captured / frac) if frac else 1.0,
            }
        )
    return pd.DataFrame(rows)


def top_fraction_stats(y: np.ndarray, score: np.ndarray, frac: float) -> dict:
    order = np.argsort(-score, kind="stable")
    k = max(1, round(len(y) * frac))
    top = np.asarray(y)[order][:k]
    base = float(np.mean(y))
    return {
        "fraction": frac,
        "contacted": int(k),
        "lapses_found": int(top.sum()),
        "capture": float(top.sum() / np.sum(y)),
        "precision": float(top.mean()),
        "lift": float(top.mean() / base) if base else None,
    }


def value_capture(
    lapsed: np.ndarray, value: np.ndarray, rank_keys: dict[str, np.ndarray], steps: int = 20
) -> dict:
    """Share of *lost revenue* (yearly giving of donors who lapsed) reached when contacting the
    top x% under each ranking. Compares risk-x-value against simple rules."""
    lost = lapsed * value
    total = lost.sum()
    out = {}
    for name, key in rank_keys.items():
        order = np.argsort(-key, kind="stable")
        cum = np.cumsum(lost[order]) / total
        n = len(order)
        curve = [0.0] + [float(cum[max(1, round(n * i / steps)) - 1]) for i in range(1, steps + 1)]
        at = {
            f"{int(f * 100)}": float(cum[max(1, round(n * f)) - 1])
            for f in (0.02, 0.05, 0.10, 0.20)
        }
        out[name] = {"at": at, "curve": curve}
    return out


def _bootstrap_ci(y: np.ndarray, score: np.ndarray, fn, n_boot: int = 300) -> tuple[float, float]:
    rng = np.random.default_rng(SEED)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].min() == y[idx].max():
            continue
        vals.append(fn(y[idx], score[idx]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(lo), float(hi)


def evaluate_scores(y: np.ndarray, score: np.ndarray) -> dict:
    prob_true, prob_pred = calibration_curve(
        y, np.clip(score, 0, 1), n_bins=10, strategy="quantile"
    )
    top10 = top_fraction_stats(y, score, 0.10)
    return {
        "roc_auc": float(roc_auc_score(y, score)),
        "roc_auc_ci": _bootstrap_ci(y, score, roc_auc_score),
        "pr_auc": float(average_precision_score(y, score)),
        "top10": top10,
        "top10_capture_ci": _bootstrap_ci(
            y, score, lambda yy, ss: top_fraction_stats(yy, ss, 0.10)["capture"]
        ),
        "top20": top_fraction_stats(y, score, 0.20),
        "gains": gains_table(y, score).to_dict("records"),
        "calibration": [
            {"predicted": float(p), "observed": float(o)}
            for p, o in zip(prob_pred, prob_true, strict=True)
        ],
    }


@dataclass
class ModelRun:
    results: dict  # name -> metrics
    chosen: str
    base_rate_train: float
    base_rate_eval: float
    n_train: int
    n_eval: int
    coefficients: pd.DataFrame
    importance: pd.DataFrame
    value_capture: dict
    oneoff_auc: dict
    setup: dict
    eval_frame: pd.DataFrame


def run_model_evaluation(
    gifts: pd.DataFrame,
    donors: pd.DataFrame,
    train_cutoffs: list[pd.Timestamp],
    eval_cutoff: pd.Timestamp,
    data_end: pd.Timestamp,
    horizon_days: int = HORIZON_DAYS,
) -> ModelRun:
    check_split(train_cutoffs, eval_cutoff, horizon_days)
    assert_no_future_information(gifts, donors, eval_cutoff)
    train = make_dataset(gifts, donors, train_cutoffs, data_end, horizon_days)
    test = make_dataset(gifts, donors, [eval_cutoff], data_end, horizon_days)
    x_train, y_train = train[FEATURE_COLUMNS], train["lapsed"].to_numpy()
    x_test, y_test = test[FEATURE_COLUMNS], test["lapsed"].to_numpy()

    lr = make_logistic().fit(x_train, y_train)
    gb = make_boosting().fit(x_train, y_train)
    scores = {
        "Logistic regression": lr.predict_proba(x_test)[:, 1],
        "Gradient boosting": gb.predict_proba(x_test)[:, 1],
        # A rule a development officer could apply by hand: call whoever has been quiet longest.
        "Rule: longest since last gift": x_test["recency_months"].to_numpy() / 24.0,
    }
    results = {name: evaluate_scores(y_test, s) for name, s in scores.items()}
    results["Logistic regression"]["brier"] = float(
        brier_score_loss(y_test, scores["Logistic regression"])
    )
    results["Gradient boosting"]["brier"] = float(
        brier_score_loss(y_test, scores["Gradient boosting"])
    )
    # Prefer the simpler model unless boosting is clearly better on ROC-AUC.
    chosen = (
        "Gradient boosting"
        if results["Gradient boosting"]["roc_auc"] - results["Logistic regression"]["roc_auc"]
        > 0.005
        else "Logistic regression"
    )

    chosen_score = scores[chosen]
    value = (test["amount_24m"] / 2).to_numpy()
    capture = value_capture(
        y_test,
        value,
        {
            "Model: risk x giving": chosen_score * value,
            "Biggest donors first": value,
            "Longest quiet first": x_test["recency_months"].to_numpy(),
        },
    )
    oneoff = (x_test["monthly_donor_active"] == 0).to_numpy()
    oneoff_auc = {
        "n": int(oneoff.sum()),
        "base_rate": float(y_test[oneoff].mean()),
        **{name: float(roc_auc_score(y_test[oneoff], s[oneoff])) for name, s in scores.items()},
    }

    coefs = lr.named_steps["clf"].coef_[0]
    coefficients = pd.DataFrame(
        {
            "feature": FEATURE_COLUMNS,
            "label": [FEATURE_LABELS[f] for f in FEATURE_COLUMNS],
            "coef_per_sd": coefs,
            "odds_ratio_per_sd": np.exp(coefs),
        }
    ).sort_values("coef_per_sd", key=np.abs, ascending=False)

    perm = permutation_importance(
        gb, x_test, y_test, scoring="roc_auc", n_repeats=5, random_state=SEED
    )
    importance = pd.DataFrame(
        {
            "feature": FEATURE_COLUMNS,
            "label": [FEATURE_LABELS[f] for f in FEATURE_COLUMNS],
            "auc_drop": perm.importances_mean,
        }
    ).sort_values("auc_drop", ascending=False)

    return ModelRun(
        results=results,
        chosen=chosen,
        base_rate_train=float(y_train.mean()),
        base_rate_eval=float(y_test.mean()),
        n_train=len(y_train),
        n_eval=len(y_test),
        coefficients=coefficients.reset_index(drop=True),
        importance=importance.reset_index(drop=True),
        value_capture=capture,
        oneoff_auc=oneoff_auc,
        setup={
            "train_cutoffs": [str(c.date()) for c in train_cutoffs],
            "eval_cutoff": str(eval_cutoff.date()),
            "horizon_days": horizon_days,
            "features": len(FEATURE_COLUMNS),
            "leakage_guard": "passed",
        },
        eval_frame=test.assign(
            score_lr=scores["Logistic regression"], score_gb=scores["Gradient boosting"]
        ),
    )
