import pandas as pd
import pytest

from donorlab.retention import cohort_triangle, lybunt_sybunt, retention_by_year

from .conftest import make_gifts

# D1: 2020, 2021, 2022   D2: 2020, 2022   D3: 2021   D4: 2021, 2022   D5: 2022
FIXTURE = make_gifts(
    [
        ("D1", "2020-03-01", 100),
        ("D1", "2021-03-01", 100),
        ("D1", "2022-03-01", 100),
        ("D2", "2020-06-01", 200),
        ("D2", "2022-06-01", 200),
        ("D3", "2021-02-01", 50),
        ("D4", "2021-09-01", 70),
        ("D4", "2022-09-01", 70),
        ("D5", "2022-11-01", 300),
    ]
)


def test_retention_by_year_hand_computed():
    r = retention_by_year(FIXTURE).set_index("year")
    assert r.loc[2020, "donors"] == 2 and pd.isna(r.loc[2020, "retention"])
    # 2021: base {D1, D2}; D1 retained -> 1/2. Both were new in 2020.
    assert r.loc[2021, "retention"] == pytest.approx(0.5)
    assert r.loc[2021, "retention_new"] == pytest.approx(0.5)
    assert pd.isna(r.loc[2021, "retention_repeat"])
    assert r.loc[2021, "new_donors"] == 2
    # 2022: base {D1, D3, D4}; D1 and D4 retained -> 2/3.
    assert r.loc[2022, "retention"] == pytest.approx(2 / 3)
    assert r.loc[2022, "retention_new"] == pytest.approx(0.5)  # D3 lost, D4 kept
    assert r.loc[2022, "retention_repeat"] == pytest.approx(1.0)  # D1 kept
    assert r.loc[2022, "reactivated"] == 1  # D2 skipped 2021, back in 2022
    assert r.loc[2022, "new_donors"] == 1  # D5
    assert r.loc[2022, "revenue"] == 100 + 200 + 70 + 300


def test_cohort_triangle_hand_computed():
    t = cohort_triangle(FIXTURE)
    assert t.loc[2020, "size"] == 2
    assert t.loc[2020, 0] == 1.0
    assert t.loc[2020, 1] == pytest.approx(0.5)  # D1 only
    assert t.loc[2020, 2] == pytest.approx(1.0)  # D1 and D2 back in 2022
    assert t.loc[2021, 1] == pytest.approx(0.5)  # D4 only
    assert pd.isna(t.loc[2021, 2]) and pd.isna(t.loc[2022, 1])


def test_lybunt_sybunt():
    g = make_gifts([("A", "2021-05-01", 100), ("B", "2020-05-01", 500), ("C", "2022-02-01", 10)])
    out = lybunt_sybunt(g, pd.Timestamp("2022-12-31")).set_index("donor_id")
    assert set(out.index) == {"A", "B"}
    assert out.loc["A", "list"] == "LYBUNT"
    assert out.loc["B", "list"] == "SYBUNT"
    assert list(out.index) == ["B", "A"], "sorted by lifetime giving, biggest first"


def test_lybunt_ignores_gifts_after_as_of():
    g = make_gifts([("A", "2021-05-01", 100), ("A", "2023-01-10", 100)])
    out = lybunt_sybunt(g, pd.Timestamp("2022-12-31"))
    assert out.loc[0, "list"] == "LYBUNT"
