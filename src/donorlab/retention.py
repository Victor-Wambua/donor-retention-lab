"""Retention rate, cohort triangle and LYBUNT / SYBUNT lists.

Definitions (calendar years, so they match how development teams usually report):

* A donor is *active in year Y* if they made at least one gift dated in Y.
* Retention rate for year Y = share of donors active in Y-1 who are also active in Y.
* *New* donors in Y-1 are those whose first-ever gift is in Y-1. *Repeat* donors are active in
  Y-1 with an earlier first gift.
* The first year of the file cannot tell "new" from "existing donor we cannot see", so the
  first-year cohort is treated as new and flagged in the docs.
"""

from __future__ import annotations

import pandas as pd


def _years(gifts: pd.DataFrame) -> pd.Series:
    return gifts["gift_date"].dt.year


def retention_by_year(gifts: pd.DataFrame) -> pd.DataFrame:
    """One row per year: donors, revenue, new/reactivated donors and retention (all/new/repeat)."""
    g = gifts.assign(year=_years(gifts))
    first_year = g.groupby("donor_id")["year"].min()
    active = {y: set(s) for y, s in g.groupby("year")["donor_id"]}
    revenue = g.groupby("year")["amount"].sum()
    rows = []
    for y in sorted(active):
        row = {
            "year": int(y),
            "donors": len(active[y]),
            "revenue": int(revenue[y]),
            "new_donors": int((first_year[list(active[y])] == y).sum()),
            "reactivated": 0,
            "retention": None,
            "retention_new": None,
            "retention_repeat": None,
            "retained": 0,
            "base": 0,
        }
        prev = active.get(y - 1)
        if prev:
            retained = prev & active[y]
            new_prev = {d for d in prev if first_year[d] == y - 1}
            repeat_prev = prev - new_prev
            row["base"] = len(prev)
            row["retained"] = len(retained)
            row["retention"] = len(retained) / len(prev)
            if new_prev:
                row["retention_new"] = len(new_prev & active[y]) / len(new_prev)
            if repeat_prev:
                row["retention_repeat"] = len(repeat_prev & active[y]) / len(repeat_prev)
            came_back = active[y] - prev
            row["reactivated"] = int(sum(1 for d in came_back if first_year[d] < y - 1))
        rows.append(row)
    return pd.DataFrame(rows)


def cohort_triangle(gifts: pd.DataFrame) -> pd.DataFrame:
    """Rows = first-gift year, columns = years since first gift, values = share still giving."""
    g = gifts.assign(year=_years(gifts))
    first_year = g.groupby("donor_id")["year"].min().rename("cohort")
    g = g.join(first_year, on="donor_id")
    last_year = int(g["year"].max())
    activity = g.drop_duplicates(["donor_id", "year"])
    sizes = first_year.value_counts().sort_index()
    out = {}
    for cohort, size in sizes.items():
        row = {}
        for offset in range(0, last_year - int(cohort) + 1):
            n = ((activity["cohort"] == cohort) & (activity["year"] == cohort + offset)).sum()
            row[offset] = n / size
        out[int(cohort)] = row
    tri = pd.DataFrame.from_dict(out, orient="index").sort_index()
    tri.index.name = "cohort"
    tri.insert(0, "size", sizes.to_numpy())
    return tri


def lybunt_sybunt(gifts: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Donors who gave before but not in the as-of year.

    LYBUNT = gave Last Year But Unfortunately Not This year (as-of year).
    SYBUNT = gave Some Year(s) But Unfortunately Not This year, and not last year either.
    Returns every such donor, biggest lifetime giving first.
    """
    year = as_of.year
    g = gifts[gifts["gift_date"] <= as_of].assign(year=lambda d: d["gift_date"].dt.year)
    by_donor = g.groupby("donor_id")
    years_active = by_donor["year"].agg(set)
    last = g.sort_values("gift_date").groupby("donor_id").tail(1).set_index("donor_id")
    table = pd.DataFrame(
        {
            "last_gift_date": last["gift_date"],
            "last_gift_amount": last["amount"],
            "lifetime_giving": by_donor["amount"].sum(),
            "gifts": by_donor["amount"].size(),
        }
    )
    in_this_year = years_active.map(lambda s: year in s)
    in_last_year = years_active.map(lambda s: (year - 1) in s)
    table["list"] = None
    table.loc[~in_this_year & in_last_year, "list"] = "LYBUNT"
    table.loc[~in_this_year & ~in_last_year, "list"] = "SYBUNT"
    table = table[table["list"].notna()]
    return (
        table.reset_index()
        .sort_values(["lifetime_giving", "donor_id"], ascending=[False, True])
        .reset_index(drop=True)
    )
