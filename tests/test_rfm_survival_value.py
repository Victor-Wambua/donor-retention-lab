import numpy as np
import pandas as pd
import pytest

from donorlab.rfm import assign_segment, quantile_score, rfm_table
from donorlab.survival import kaplan_meier
from donorlab.value import concentration

from .conftest import make_gifts


def test_quantile_score_even_split():
    s = quantile_score(pd.Series(range(1, 11)))
    assert list(s) == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]


def test_quantile_score_ties_share_a_score_and_order_does_not_matter():
    a = quantile_score(pd.Series([5, 5, 5, 1]))
    b = quantile_score(pd.Series([1, 5, 5, 5]))
    assert sorted(a) == sorted(b)
    assert a.iloc[0] == a.iloc[1] == a.iloc[2]


def test_quantile_score_lower_is_better_for_recency():
    s = quantile_score(pd.Series([10, 20, 30, 40, 50]), higher_is_better=False)
    assert list(s) == [5, 4, 3, 2, 1]


@pytest.mark.parametrize(
    ("r", "f", "m", "new", "expected"),
    [
        (5, 5, 5, False, "Champions"),
        (4, 4, 4, False, "Champions"),
        (3, 4, 4, False, "Loyal"),
        (2, 5, 5, False, "At risk"),
        (4, 1, 2, False, "Occasional"),
        (1, 1, 1, False, "Hibernating"),
        (5, 5, 5, True, "New"),
    ],
)
def test_assign_segment(r, f, m, new, expected):
    assert assign_segment(r, f, m, new) == expected


def test_rfm_table_named_segments():
    rows = [("A", f"{y}-{m:02d}-15", 1000) for y in (2024, 2025) for m in range(1, 13)]
    rows += [("B", "2024-05-10", 100), ("C", "2022-01-10", 900), ("D", "2025-12-01", 200)]
    out = rfm_table(make_gifts(rows), pd.Timestamp("2025-12-31")).set_index("donor_id")
    assert out.loc["C", "segment"] == "Lapsed"  # nothing in the last 24 months
    assert out.loc["D", "segment"] == "New"  # first gift within 12 months
    assert out.loc["A", "frequency"] == 24
    assert out.loc["A", "segment"] == "Champions"
    assert out.loc["B", "monetary"] == 100


def test_kaplan_meier_hand_computed():
    km = kaplan_meier(np.array([1, 2, 2, 3, 4, 5]), np.array([1, 1, 0, 1, 0, 1], dtype=bool))
    s = km.set_index("time")["survival"]
    assert s[1] == pytest.approx(5 / 6)
    assert s[2] == pytest.approx(5 / 6 * 4 / 5)
    assert s[3] == pytest.approx(5 / 6 * 4 / 5 * 2 / 3)
    assert s[5] == pytest.approx(0.0)
    assert (km["ci_low"] <= km["survival"]).all() and (km["survival"] <= km["ci_high"]).all()


def test_kaplan_meier_all_censored_never_drops():
    km = kaplan_meier(np.array([3, 4, 5]), np.zeros(3, dtype=bool))
    assert km["survival"].eq(1.0).all()


def test_concentration_hand_computed():
    amounts = [1000] + [10] * 9  # donor D0 gives 1000, nine donors give 10 each
    rows = [(f"D{i}", "2025-06-01", a) for i, a in enumerate(amounts)]
    c = concentration(make_gifts(rows), pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"))
    assert c["donors"] == 10 and c["revenue"] == 1090
    assert c["top_10pct_share"] == pytest.approx(1000 / 1090)
    assert c["donors_for_half_of_revenue"] == 1
    assert sum(c["decile_share"]) == pytest.approx(1.0)
