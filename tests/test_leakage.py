import numpy as np
import pandas as pd
import pytest

import donorlab.features as features
from donorlab.features import (
    LeakageError,
    assert_no_future_information,
    build_features,
    build_labels,
    check_split,
)
from donorlab.model import run_model_evaluation

from .conftest import make_gifts

CUTOFF = pd.Timestamp("2023-12-31")


def test_features_ignore_the_future(synth_small):
    _, donors, gifts = synth_small
    assert_no_future_information(gifts, donors, CUTOFF)  # must not raise


def test_features_do_not_move_when_future_gifts_change(synth_small):
    _, donors, gifts = synth_small
    changed = gifts.copy()
    changed.loc[changed["gift_date"] > CUTOFF, "amount"] *= 100
    pd.testing.assert_frame_equal(
        build_features(gifts, donors, CUTOFF), build_features(changed, donors, CUTOFF)
    )


def test_guard_catches_a_deliberately_leaky_feature_builder(synth_small, monkeypatch):
    _, donors, gifts = synth_small
    honest = features.build_features

    def leaky(g, d, cutoff, active_months=24):
        return honest(g, d, pd.Timestamp("2025-12-31"), active_months)  # peeks at everything

    monkeypatch.setattr(features, "build_features", leaky)
    with pytest.raises(LeakageError):
        assert_no_future_information(gifts, donors, CUTOFF)


def test_thank_you_after_cutoff_is_not_yet_known():
    g = make_gifts([("D1", "2023-12-20", 500), ("D1", "2023-03-01", 500)])
    g.loc[0, "acknowledged_date"] = pd.Timestamp("2024-01-10")  # thanked after the cutoff
    g.loc[1, "acknowledged_date"] = pd.Timestamp("2023-03-11")  # thanked in 10 days
    donors = pd.DataFrame(
        {
            "donor_id": ["D1"],
            "name": ["x"],
            "phone": [""],
            "channel": ["events"],
            "donor_type": ["individual"],
        }
    )
    before = build_features(g, donors, CUTOFF)
    after = build_features(g, donors, pd.Timestamp("2024-02-01"))
    assert (
        before.loc["D1", "thanks_days_avg"] == 10.0
    )  # the 21-day thank-you is invisible on 31 Dec
    assert after.loc["D1", "thanks_days_avg"] == pytest.approx((10 + 21) / 2)


def test_split_must_close_label_windows_before_evaluation():
    t = pd.Timestamp
    check_split([t("2022-12-31"), t("2023-12-31")], t("2024-12-31"))  # fine
    with pytest.raises(LeakageError):
        check_split([t("2023-12-31")], t("2024-06-30"))  # label window runs past eval cutoff
    with pytest.raises(LeakageError):
        check_split([t("2024-12-31")], t("2024-12-31"))


def test_labels_need_full_follow_up():
    g = make_gifts([("D1", "2023-05-01", 100)])
    with pytest.raises(ValueError, match="not enough follow-up"):
        build_labels(g, pd.Index(["D1"]), CUTOFF, data_end="2024-06-30")


def test_labels_are_no_gift_in_next_12_months():
    g = make_gifts(
        [
            ("A", "2023-05-01", 1),
            ("A", "2024-03-01", 1),
            ("B", "2023-06-01", 1),
            ("B", "2025-01-02", 1),
        ]
    )
    y = build_labels(g, pd.Index(["A", "B"]), CUTOFF, data_end="2024-12-31")
    assert y["A"] == 0 and y["B"] == 1  # B's next gift falls outside the 12-month window


def test_model_run_refuses_overlapping_windows(synth_small):
    _, donors, gifts = synth_small
    t = pd.Timestamp
    with pytest.raises(LeakageError):
        run_model_evaluation(gifts, donors, [t("2024-06-30")], t("2024-12-31"), t("2025-12-31"))


def test_model_beats_chance_on_a_later_period(synth_small):
    cfg, donors, gifts = synth_small
    t = pd.Timestamp
    run = run_model_evaluation(
        gifts, donors, [t("2022-12-31"), t("2023-12-31")], t("2024-12-31"), cfg.end_date
    )
    assert run.results["Logistic regression"]["roc_auc"] > 0.65
    assert run.setup["leakage_guard"] == "passed"
    assert np.isfinite(run.results["Gradient boosting"]["pr_auc"])
