"""Build the one-file HTML briefing from ``analysis.json``.

The page is self-contained: inline CSS and inline SVG, system fonts, no scripts, no network.
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

from . import svgcharts as sc
from .report_css import CSS
from .schema import SYNTHETIC_BANNER

LOGO = (
    '<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#14213D"/>'
    '<path d="M7 21c4 0 5-9 9-9s5 6 9 6" stroke="#fff" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
    '<circle cx="25" cy="18" r="3" fill="#FCA311"/></svg>'
)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def kes(n: float) -> str:
    n = float(n)
    if abs(n) >= 1_000_000:
        return f"KES {n / 1_000_000:.1f}M"
    if abs(n) >= 10_000:
        return f"KES {n / 1_000:.0f}K"
    return f"KES {n:,.0f}"


def pct(x: float | None, d: int = 0) -> str:
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def num(n: float) -> str:
    return f"{n:,.0f}"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def data_details(caption: str, headers: list[str], rows: list[list[str]], summary: str = "") -> str:
    """The numbers behind a chart, in a collapsed table, for readers who cannot see the chart."""
    return (
        '<details class="data"><summary>'
        f"{escape(summary or 'Show the chart data as a table')}</summary>"
        f"{table(headers, rows, caption=caption, sticky=True)}</details>"
    )


def chart(
    svg: str,
    title: str,
    caption: str = "",
    *,
    legend: str = "",
    data: str = "",
    side: bool = True,
) -> str:
    cap = f"<figcaption>{caption}</figcaption>" if caption else ""
    label = escape(f"{title}, scrollable chart area")
    return (
        f'<figure class="fig{" side" if side else ""}"><div class="fig-main">{legend}'
        f'<div class="chart-wrap" role="group" tabindex="0" aria-label="{label}">{svg}</div>{data}</div>'
        f"{cap}</figure>"
    )


def table(
    headers: list[str],
    rows: list[list[str]],
    text_cols: set[int] | None = None,
    *,
    caption: str,
    row_header: bool = True,
    sticky: bool = True,
    stack: bool = False,
) -> str:
    """A data table with a visible caption. The first column is the row header unless told otherwise.

    ``stack`` turns each row into a labelled block on narrow screens (used for the call list).
    """
    text_cols = text_cols or set()
    cid = "t-" + _slug(caption)
    ro = (lambda r: f' role="{r}"') if stack else (lambda r: "")
    head = "".join(
        f'<th{ro("columnheader")} class="{"text" if i in text_cols else ""}" scope="col">{h}</th>'
        for i, h in enumerate(headers)
    )

    def cell(i: int, c: str) -> str:
        cls = f' class="{"text" if i in text_cols else ""}"'
        if row_header and i == 0:
            return f'<th{ro("rowheader")}{cls} scope="row">{c}</th>'
        label = (
            f' data-label="{escape("Rank" if headers[i] == "#" else headers[i])}"' if stack else ""
        )
        return f"<td{ro('cell')}{cls}{label}>{c}</td>"

    body = "".join(
        f"<tr{ro('row')}>" + "".join(cell(i, c) for i, c in enumerate(r)) + "</tr>" for r in rows
    )
    klass = " ".join(x for x in ("sticky" if sticky else "", "stack" if stack else "") if x)
    return (
        f'<div class="table-wrap" role="group" tabindex="0" aria-labelledby="{cid}">'
        f'<table class="{klass}"{ro("table")}><caption id="{cid}">{escape(caption)}</caption>'
        f"<thead{ro('rowgroup')}><tr{ro('row')}>{head}</tr></thead><tbody{ro('rowgroup')}>{body}</tbody></table></div>"
    )


def _kpis(a: dict) -> str:
    k = a["kpis"]
    y = k["year"]
    growth = k["revenue"] / k["revenue_prev"] - 1
    cap = a["model"]["value_capture"]["Model: risk x giving"]["at"]["10"]
    cards = [
        (kes(k["revenue"]), f"raised in {y} ({growth:+.0%} on {y - 1})"),
        (num(k["donors"]), f"donors gave in {y} (vs {num(k['donors_prev'])} in {y - 1})"),
        (
            pct(k["retention"], 1),
            f"of {y - 1} donors gave again · new donors {pct(k['retention_new'])}, repeat {pct(k['retention_repeat'])}",
        ),
        (pct(k["top10_share"]), f"of {y} revenue came from the top 10% of donors"),
        (pct(a["survival"]["survival_12m"]), "of monthly donors are still giving after 12 months"),
        (pct(cap), "of revenue that lapses is reached by calling the top 10% by value at risk"),
    ]
    return (
        '<ul class="figures" role="list" aria-label="Headline figures">'
        + "".join(
            f'<li><span class="v">{v}</span><span class="l">{escape(label)}</span></li>'
            for v, label in cards
        )
        + "</ul>"
    )


def _retention(a: dict) -> str:
    r = [x for x in a["retention"] if x["retention"] is not None]
    cats = [str(x["year"]) for x in r]
    svg = sc.grouped_bars(
        cats,
        {
            "All donors": [x["retention"] for x in r],
            "First-year donors": [x["retention_new"] for x in r],
            "Repeat donors": [x["retention_repeat"] for x in r],
        },
        title="Donor retention rate by year",
        desc="Share of the previous year's donors who gave again, split into first-year and repeat donors.",
        y_max=1.0,
        legend=False,
    )
    rows = [
        [
            str(x["year"]),
            num(x["donors"]),
            num(x["new_donors"]),
            num(x["reactivated"]),
            num(x["base"]) if x["base"] else "-",
            pct(x["retention"], 1) if x["retention"] is not None else "-",
            kes(x["revenue"]),
        ]
        for x in a["retention"]
    ]
    ret_data = [
        [
            str(x["year"]),
            pct(x["retention"], 1),
            pct(x["retention_new"], 1) if x["retention_new"] is not None else "-",
            pct(x["retention_repeat"], 1) if x["retention_repeat"] is not None else "-",
        ]
        for x in r
    ]
    k = a["kpis"]
    lyb = a["lybunt"]
    return f"""
<section id="retention" aria-labelledby="h-retention"><h2 id="h-retention">1. Retention</h2>
<p>A donor is retained in a year if they gave in the year before and gave again. In {k["year"]},
<strong>{pct(k["retention"], 1)}</strong> of {k["year"] - 1}'s donors gave again. Across all years the
average is {pct(k["mean_retention_all_years"], 1)}. Repeat donors come back far more often than
first-year donors, which is why the second gift is the one to protect.</p>
{chart(svg, "Donor retention rate by year", "The 2020 cohort has no earlier year to compare with, so the first bars start in 2021. Repeat donors need two years of history, so they start in 2022.", legend=sc.legend_html(["All donors", "First-year donors", "Repeat donors"]), data=data_details("Retention rate by year, by donor group", ["Year", "All donors", "First-year donors", "Repeat donors"], ret_data))}
{table(["Year", "Donors", "New", "Won back", "Base (prior year)", "Retention", "Revenue"], rows, caption="Donors and retention by year")}
<p class="note">&ldquo;Won back&rdquo; = donors who gave this year, skipped last year and had given before that.</p>
<div class="callout"><p><strong>Win-back pool.</strong> {num(lyb["lybunt"])} donors gave last year but not this year
(LYBUNT), with {kes(lyb["lybunt_giving"])} of lifetime giving. A further {num(lyb["sybunt"])} gave in earlier years only
(SYBUNT). Both lists are written to <code>out/lybunt_sybunt.csv</code>.</p></div>
</section>"""


def _cohorts(a: dict) -> str:
    rows = a["cohorts"]
    n_cols = max(
        len([k for k in r if k not in ("cohort", "size") and r[k] is not None]) for r in rows
    )
    values = [[r.get(str(i)) for i in range(n_cols)] for r in rows]
    svg = sc.heatmap(
        [str(r["cohort"]) for r in rows],
        [str(i) for i in range(n_cols)],
        values,
        row_notes=[f"n = {num(r['size'])}" for r in rows],
        title="Cohort retention triangle",
        desc="Share of each first-gift-year cohort that gave in each later year.",
    )
    coh_data = data_details(
        "Share of each cohort giving, by years since first gift",
        ["Cohort", "Size"] + [f"Year {i}" for i in range(n_cols)],
        [
            [str(r["cohort"]), num(r["size"])]
            + [pct(r.get(str(i))) if r.get(str(i)) is not None else "-" for i in range(n_cols)]
            for r in rows
        ],
    )
    y1 = [r["1"] for r in rows if r.get("1") is not None]
    return f"""
<section id="cohorts" aria-labelledby="h-cohorts"><h2 id="h-cohorts">2. Cohorts</h2>
<p>Each row is the donors whose first gift fell in that year. Each column is how many years later. The
number is the share of that cohort still giving. Year 0 is 100% by definition. Reading down a column shows
whether newer cohorts hold on better or worse than older ones. Year-one retention ranges from
{pct(min(y1))} to {pct(max(y1))} across cohorts.</p>
{chart(svg, "Cohort retention triangle", "Stronger colour = a larger share of the cohort is still giving. The 2020 cohort is everyone the file shows from its first year, so it may include donors who first gave earlier.", data=coh_data)}
</section>"""


def _segments_channels(a: dict) -> str:
    seg_rows = [
        [
            escape(s["segment"]),
            num(s["donors"]),
            pct(s["share_of_donors"]),
            kes(s["revenue_24m"]),
            pct(s["share_of_revenue"], 1),
            f"{s['median_recency_days']:.0f} d" if s["median_recency_days"] is not None else "-",
        ]
        for s in a["segments"]
    ]
    ch_rows = [
        [
            escape(c["channel"].replace("_", " ")),
            num(c["donors"]),
            kes(c["median_gift"]),
            kes(c["mean_gift"]),
            kes(c["value_24m"]) if c["value_24m"] is not None else "-",
            pct(c["year_one_retention"]) if c["year_one_retention"] is not None else "-",
            pct(c["recurring_share_of_donors"]),
        ]
        for c in sorted(a["channels"], key=lambda c: -c["donors"])
    ]
    return f"""
<section id="segments" aria-labelledby="h-segments"><h2 id="h-segments">3. Who the donors are</h2>
<h3>RFM segments</h3>
<p>Each donor is scored 1 to 5 on recency, frequency and money over the last 24 months, by percentile rank
(ties share a score). The score pair then maps to a named segment. Rules are listed in the README.</p>
{table(["Segment", "Donors", "Share of file", "Giving, last 24 months", "Share of giving", "Median days since last gift"], seg_rows, caption="Donors by RFM segment")}
<h3>Value by acquisition channel</h3>
<p>&ldquo;24-month value&rdquo; is what an average donor gave in their first 24 months, counted only for
donors who have had a full 24 months. Year-one retention is the share who gave again the next calendar year.
Institutional donors are corporate and foundation gifts: few donors, large gifts.</p>
{table(["Channel", "Donors", "Median gift", "Mean gift", "24-month value", "Year-one retention", "Monthly donors"], ch_rows, caption="Value by acquisition channel")}
</section>"""


def _money(a: dict) -> str:
    s = a["seasonality"]
    season = sc.column_chart(
        MONTHS,
        [x["share_of_year"] for x in s],
        highlight={11},
        title="Share of a year's revenue by calendar month",
        desc="Average share of annual giving falling in each month; December is the peak.",
        fmt=lambda v: f"{v:.0%}",
        width=480,
    )
    c = a["concentration"]
    dec = sc.column_chart(
        [f"D{i}" for i in range(1, 11)],
        c["decile_share"],
        highlight={0},
        title="Share of revenue by donor decile",
        desc="Donors ranked by giving and split into ten equal groups; D1 is the top tenth.",
        fmt=lambda v: f"{v:.0%}",
        width=480,
    )
    dec_peak = max(s, key=lambda x: x["share_of_year"])
    return f"""
<section id="money" aria-labelledby="h-money"><h2 id="h-money">4. Where the money comes from</h2>
<div class="pair">
<div>
<h3>Timing</h3>
{chart(season, "Share of a year's revenue by calendar month", f"{MONTHS[dec_peak['month'] - 1]} carries {pct(dec_peak['share_of_year'])} of a typical year. January, May and September are school-term fee months and run weak for one-off gifts. The tallest bar is hatched.", side=False, data=data_details("Share of a year's revenue by calendar month", ["Month", "Share of year"], [[m, pct(x["share_of_year"], 1)] for m, x in zip(MONTHS, s, strict=True)]))}
</div>
<div>
<h3>Concentration</h3>
{chart(dec, "Share of revenue by donor decile", f"The top 10% of donors gave {pct(c['top_10pct_share'])} of {a['kpis']['year']} revenue; the top 1% gave {pct(c['top_1pct_share'])}. {num(c['donors_for_half_of_revenue'])} donors account for half. D1, the top tenth, is hatched.", side=False, data=data_details("Share of revenue by donor decile", ["Decile", "Share of revenue"], [[f"D{i}", pct(v, 1)] for i, v in enumerate(c["decile_share"], 1)]))}
</div>
</div>
</section>"""


def _survival(a: dict) -> str:
    sv = a["survival"]
    curves = {}
    for name, pts in sv["curves"].items():
        curves[name] = [(p["time"], p["survival"]) for p in pts]
    max_t = max(t for pts in curves.values() for t, _ in pts)
    x_max = min(60.0, float(int(max_t) + 1))
    svg = sc.line_chart(
        {k: [(min(t, x_max), s) for t, s in v if t <= x_max] for k, v in curves.items()},
        title="Kaplan-Meier survival of monthly donors",
        desc="Share of monthly donors still giving, by months since their first monthly gift, by typical monthly gift size.",
        x_label="Months since first monthly gift",
        y_label="Share still giving",
        x_max=x_max,
        step=True,
        dashed={"All monthly donors"},
        x_ticks=6,
        legend=False,
    )
    probes = [6, 12, 24, 36, 48, 60]

    def surv_at(pts: list[dict], t: int) -> str:
        if t > pts[-1]["time"]:
            return "-"
        return pct([p["survival"] for p in pts if p["time"] <= t][-1])

    surv_data = data_details(
        "Share of monthly donors still giving, by months since first monthly gift",
        ["Group"] + [f"{t} months" for t in probes],
        [[name] + [surv_at(pts, t) for t in probes] for name, pts in sv["curves"].items()],
    )
    return f"""
<section id="monthly" aria-labelledby="h-monthly"><h2 id="h-monthly">5. Monthly donors</h2>
<p>{num(sv["donors"])} donors gave monthly at some point; {num(sv["still_giving"])} are still giving and
{num(sv["stopped"])} have stopped. The survival curve (Kaplan-Meier, implemented in this repo) shows how long
they keep going: <strong>{pct(sv["survival_6m"])}</strong> are still giving at 6 months,
<strong>{pct(sv["survival_12m"])}</strong> at 12 and <strong>{pct(sv["survival_24m"])}</strong> at 24. Donors still
giving at the end of the data are counted as censored, not as lost.</p>
{chart(svg, "Kaplan-Meier survival of monthly donors", "Curves are split by the donor's typical monthly gift. The dashed line is everyone. A dash in the data table means no donor in that group has been followed that long.", legend=sc.legend_html(list(curves), "line", dashed={"All monthly donors"}), data=surv_data)}
</section>"""


def _model(a: dict) -> str:
    m = a["model"]
    res = m["results"]
    names = ["Logistic regression", "Gradient boosting", "Rule: longest since last gift"]
    rows = []
    for n in names:
        r = res[n]
        lo, hi = r["roc_auc_ci"]
        cl, ch = r["top10_capture_ci"]
        rows.append(
            [
                escape(n) + (' <span class="chosen">chosen</span>' if n == m["chosen"] else ""),
                f'{r["roc_auc"]:.3f} <span class="ci">{lo:.3f}-{hi:.3f}</span>',
                f"{r['pr_auc']:.3f}",
                f'{pct(r["top10"]["capture"], 1)} <span class="ci">{pct(cl, 1)}-{pct(ch, 1)}</span>',
                f"{r['top10']['lift']:.2f}x",
                f"{r['brier']:.3f}" if "brier" in r else "-",
            ]
        )
    gains = sc.line_chart(
        {n: [(g["contacted_share"], g["captured_share"]) for g in res[n]["gains"]] for n in names},
        title="Gains chart: share of lapses found by contacting the top x% by risk",
        desc="Cumulative share of lapsing donors found as the call list grows, for each model and a rule of thumb.",
        x_label="Share of donors contacted, highest risk first",
        y_label="Share of lapses found",
        x_max=1.0,
        x_fmt=lambda v: f"{v:.0%}",
        diagonal="random order",
        dashed={"Rule: longest since last gift"},
        x_ticks=5,
        legend=False,
        width=480,
    )
    vc = m["value_capture"]
    vnames = list(vc)
    value = sc.line_chart(
        {n: [(i / 20, v) for i, v in enumerate(vc[n]["curve"])] for n in vnames},
        title="Share of lapsing revenue reached by contacting the top x%",
        desc="Cumulative share of yearly giving from donors who lapsed, by contact order.",
        x_label="Share of donors contacted",
        y_label="Share of lapsing revenue reached",
        x_max=1.0,
        x_fmt=lambda v: f"{v:.0%}",
        diagonal="random order",
        dashed={"Longest quiet first"},
        x_ticks=5,
        legend=False,
        width=480,
    )
    cal = sc.line_chart(
        {
            "Logistic regression": [
                (c["predicted"], c["observed"]) for c in res["Logistic regression"]["calibration"]
            ],
            "Gradient boosting": [
                (c["predicted"], c["observed"]) for c in res["Gradient boosting"]["calibration"]
            ],
        },
        title="Calibration: predicted versus observed lapse rate",
        desc="Donors grouped into ten equal groups by predicted risk; observed lapse share against mean prediction.",
        x_label="Predicted probability of lapsing",
        y_label="Observed share who lapsed",
        x_max=1.0,
        x_fmt=lambda v: f"{v:.0%}",
        diagonal="perfect calibration",
        points={"Logistic regression", "Gradient boosting"},
        x_ticks=5,
        legend=False,
    )
    co = m["coefficients"][:10]
    drivers = sc.diverging_bars(
        [c["label"] for c in co],
        [c["coef_per_sd"] for c in co],
        title="Logistic regression: what moves lapse risk",
        desc="Coefficient per one standard deviation of each feature; positive means more likely to lapse.",
        pos_note="more likely to lapse",
        neg_note="more likely to stay",
    )
    probes = (0.05, 0.1, 0.2, 0.3, 0.5)
    gains_data = data_details(
        "Share of lapses found by contacting the top x% by risk",
        ["Share contacted", *names],
        [
            [pct(p)]
            + [
                pct(
                    next(
                        g["captured_share"]
                        for g in res[n]["gains"]
                        if abs(g["contacted_share"] - p) < 1e-9
                    )
                )
                for n in names
            ]
            for p in probes
        ],
    )
    value_data = data_details(
        "Share of lapsing revenue reached by contacting the top x%",
        ["Share contacted", *vnames],
        [[pct(p), *[pct(vc[n]["curve"][round(p * 20)]) for n in vnames]] for p in probes],
    )
    cal_data = data_details(
        "Predicted and observed lapse rate by risk group",
        [
            "Risk group (lowest first)",
            "Logistic: predicted",
            "Logistic: observed",
            "Boosting: predicted",
            "Boosting: observed",
        ],
        [
            [
                str(i + 1),
                pct(lr["predicted"]),
                pct(lr["observed"]),
                pct(gb["predicted"]),
                pct(gb["observed"]),
            ]
            for i, (lr, gb) in enumerate(
                zip(
                    res["Logistic regression"]["calibration"],
                    res["Gradient boosting"]["calibration"],
                    strict=True,
                )
            )
        ],
    )
    drivers_data = data_details(
        "Coefficient and odds ratio per standard deviation, top ten features",
        ["Feature", "Coefficient (log-odds per SD)", "Odds ratio per SD"],
        [
            [escape(c["label"]), f"{c['coef_per_sd']:+.2f}", f"{c['odds_ratio_per_sd']:.2f}x"]
            for c in co
        ],
    )
    driver_rows = [
        [
            escape(c["label"]),
            f"{c['odds_ratio_per_sd']:.2f}x",
            "higher risk" if c["coef_per_sd"] > 0 else "lower risk",
        ]
        for c in co[:6]
    ]
    s = m["setup"]
    cap10 = res[m["chosen"]]["top10"]
    oa = m["oneoff_auc"]
    v10 = vc["Model: risk x giving"]["at"]["10"]
    b10 = vc["Biggest donors first"]["at"]["10"]
    v2 = vc["Model: risk x giving"]["at"]["2"]
    b2 = vc["Biggest donors first"]["at"]["2"]
    return f"""
<section id="model" aria-labelledby="h-model"><h2 id="h-model">6. Lapse-risk model</h2>
<p><strong>Question.</strong> For each donor who gave in the last 24 months, how likely is it that they make
<em>no</em> gift in the next 12 months? <strong>Setup.</strong> Features are computed as of a cutoff date, using only
what was known on that date. Training uses cutoffs {escape(", ".join(s["train_cutoffs"]))} (labels: the 12 months after
each). Evaluation uses a later cutoff, {escape(s["eval_cutoff"])}, with labels from the following year, so the model never sees
the outcome it is scored on. A guard test confirms that changing the future leaves every feature unchanged.
Trained on {num(m["n_train"])} donor-cutoff rows, evaluated on {num(m["n_eval"])} donors, of whom
{pct(m["base_rate_eval"], 1)} lapsed.</p>
{table(["Model", "ROC-AUC (95% CI)", "PR-AUC", "Lapses found in top 10%", "Lift at top 10%", "Brier"], rows, caption="Lapse models compared on the evaluation set")}
<p class="note">CIs are bootstrap intervals over the evaluation donors. Lift at 10% is capped near
{1 / m["base_rate_eval"]:.2f}x because {pct(m["base_rate_eval"])} of this donor file lapses: when most donors are leaving,
ranking has little room at the top. That is why the value view below matters more than AUC.</p>
<div class="callout"><p><strong>Reading it honestly.</strong> Calling the top 10% by risk finds
{pct(cap10["capture"], 1)} of lapses (random order finds 10%). Ranking by <em>risk times yearly giving</em> reaches
{pct(v10)} of the revenue that lapses with the top 10% of donors, against {pct(b10)} for &ldquo;call the biggest donors&rdquo;
and {pct(vc["Longest quiet first"]["at"]["10"])} for &ldquo;call whoever has been quiet longest&rdquo;. At a 2% list
(about the size of a monthly call list) risk times giving reaches {pct(v2)} versus {pct(b2)} for the biggest donors: no real
difference. The model adds most in the middle of the file.</p></div>
<div class="pair">
{chart(gains, "Gains chart: share of lapses found by contacting the top x% by risk", "Most donors lapse, so every curve stays close to the diagonal early on.", legend=sc.legend_html(names, "line", dashed={"Rule: longest since last gift"}), data=gains_data, side=False)}
{chart(value, "Share of lapsing revenue reached by contacting the top x%", "Weighting by yearly giving separates the rankings much more.", legend=sc.legend_html(vnames, "line", dashed={"Longest quiet first"}), data=value_data, side=False)}
</div>
{chart(cal, "Calibration: predicted versus observed lapse rate", "Points on the dashed line mean predicted risk matches reality.", legend=sc.legend_html(["Logistic regression", "Gradient boosting"], "line", points={"Logistic regression", "Gradient boosting"}), data=cal_data)}
<h3>What moves risk, in plain language</h3>
{table(["Feature", "Odds of lapsing per +1 SD", "Direction"], driver_rows, text_cols={2}, caption="Six features that move lapse risk most")}
<p class="note">An odds ratio of 0.40x means the odds of lapsing fall to 40% of their starting value for each one-standard-deviation increase.</p>
{chart(drivers, "Logistic regression: what moves lapse risk", "Standardised logistic-regression coefficients (log-odds per standard deviation). Gradient boosting reaches a similar ranking; its permutation importances are in analysis.json. Bars to the right (amber) raise the risk of lapsing; bars to the left (navy) lower it.", data=drivers_data)}
<div class="callout warn"><p><strong>Caveats.</strong></p>
<p>1. These figures come from <strong>synthetic data</strong>. The data was generated by rules in
<code>donorlab/synth.py</code>, and the model is partly rediscovering those rules. A good score proves the
pipeline works. It says nothing about how well it would do on a real donor file.</p>
<p>2. The thank-you effect and every other driver above is an assumption built into the generator, not a finding about donors.</p>
<p>3. Among one-off donors only (excluding active monthly donors, {pct(oa["base_rate"])} of whom lapse) ROC-AUC falls to
{oa["Logistic regression"]:.3f} (logistic) and {oa["Gradient boosting"]:.3f} (boosting). The monthly-donor flag does a lot of the work.</p>
<p>4. A hidden &ldquo;engagement&rdquo; variable in the generator is never shown to the model, which is why accuracy is capped.</p></div>
</section>"""


def _contacts(a: dict, include: bool) -> str:
    if not include:
        return """
<section id="contacts" aria-labelledby="h-contacts"><h2 id="h-contacts">7. Who to contact this month</h2>
<p>The ranked list with names, phone numbers and reasons is in <code>out/contact_list.csv</code>. It is left out of
this page because the data is not marked synthetic and the page may be shared. Re-run
<code>donorlab report --include-contacts</code> to show it here.</p></section>"""
    rows = [
        [
            str(c["rank"]),
            f'{escape(c["name"])}<br><span class="id">{escape(c["donor_id"])}</span>',
            f"{c['risk_score']:.0%}",
            num(c["value_at_risk_kes"]),
            escape(c["top_reasons"]),
            escape(c["suggested_action"]),
        ]
        for c in a["contact_preview"]
    ]
    return f"""
<section id="contacts" aria-labelledby="h-contacts"><h2 id="h-contacts">7. Who to contact this month</h2>
<p>Donors are ranked by <strong>value at risk</strong>: the model's lapse probability times the donor's average yearly
giving over the last 24 months. Donors under a 30% risk score are left out, and corporate or foundation donors are
capped at 20 on the list because a relationship manager, not a call queue, should handle them. The full list
(100 rows by default) is <code>out/contact_list.csv</code>. The first 15 are shown. Reasons come from the logistic
model: the three features pushing that donor's risk up most.</p>
{table(["#", "Donor", "Risk", "Value at risk (KES)", "Top reasons", "Suggested action"], rows, text_cols={1, 4, 5}, caption="The first 15 donors on the call list", row_header=False, stack=True)}
<p class="note">Names, IDs and phone numbers are fake. {num(a["kpis"]["active_donors_scored"])} active donors were scored;
{a["kpis"]["expected_lapses_next_12m"]:,.0f} are expected to lapse in the next 12 months at current rates.</p>
</section>"""


def _next(a: dict) -> str:
    k = a["kpis"]
    m = a["model"]
    ch = {c["channel"]: c for c in a["channels"] if c["year_one_retention"] is not None}
    worst = min(ch.values(), key=lambda c: c["year_one_retention"])
    best = max(
        (c for c in ch.values() if c["channel"] != "institutional"),
        key=lambda c: c["year_one_retention"],
    )
    top_driver = m["coefficients"][0]
    thanks = next((c for c in m["coefficients"] if c["feature"] == "thanks_days_avg"), None)
    sv = a["survival"]
    return f"""
<section id="next" aria-labelledby="h-next"><h2 id="h-next">8. What to do next</h2>
<ol class="actions">
<li><strong>Work the list, then measure it.</strong> Start with the top 100 on <code>contact_list.csv</code> this
month. Hold back a random tenth of the list as a comparison group so that, in six months, you can see whether calling
actually changed who gave. Without that, a retention uplift can't be told apart from the model picking people who
would have stayed anyway.</li>
<li><strong>Protect the second gift.</strong> First-year donors came back at {pct(k["retention_new"])} against
{pct(k["retention_repeat"])} for repeat donors. A welcome contact and a second ask within 90 days costs little.
{escape(worst["channel"].replace("_", " ")).capitalize()} donors are weakest at {pct(worst["year_one_retention"])} year-one
retention; {escape(best["channel"].replace("_", " "))} is strongest among individuals at {pct(best["year_one_retention"])}.</li>
<li><strong>Offer a monthly option.</strong> Active monthly donors have the strongest protective effect in the model
(odds of lapsing x{top_driver["odds_ratio_per_sd"]:.2f} per standard deviation for the top driver, {escape(top_driver["label"].lower())}).
{pct(sv["survival_12m"])} of monthly donors are still giving after 12 months.</li>
<li><strong>Check thank-you speed in your own data.</strong> In this synthetic file slower thank-yous go with higher lapse
risk{f" (odds x{thanks['odds_ratio_per_sd']:.2f} per standard deviation)" if thanks else ""}. That was built into the generator.
Whether it is true for your donors is a question to test on real data, ideally by thanking a random half faster.</li>
<li><strong>Look after the top.</strong> {pct(k["top10_share"])} of revenue comes from 10% of donors. Give each of the
largest donors a named owner, and review any whose giving has dropped.</li>
</ol>
<div class="callout"><p><strong>Limits and ethics.</strong> A score is a prompt for a person to look, not a decision. Do not
contact people because a model said so without a human reading the reasons first. Avoid pressing donors who may be in
difficulty: a donor whose gifts fall after a bereavement or job loss should get a kind note, not a harder ask. Respect
opt-outs and the Kenya Data Protection Act 2019; keep exports of donor data on controlled devices. The model uses only
giving behaviour and acquisition channel, nothing about who the donor is.</p></div>
</section>"""


def render_report(analysis: dict, include_contacts: bool | None = None) -> str:
    meta = analysis["meta"]
    k = analysis["kpis"]
    y = k["year"]
    synthetic = meta["synthetic"]
    if include_contacts is None:
        include_contacts = synthetic
    if synthetic:
        banner = (
            f'<div class="banner" role="note"><div class="wrap"><strong>SYNTHETIC DATA.</strong> '
            f"{escape(SYNTHETIC_BANNER.removeprefix('SYNTHETIC DATA: ')[:1].upper() + SYNTHETIC_BANNER.removeprefix('SYNTHETIC DATA: ')[1:])} Figures here show the pipeline working, not "
            "any real charity's results.</div></div>"
        )
    else:
        banner = (
            '<div class="banner" role="note"><div class="wrap"><strong>CHECK BEFORE SHARING.</strong> '
            "This briefing was built from a data file, not the synthetic demo. Loader and model have been tested only on "
            "synthetic data.</div></div>"
        )
    cap10 = analysis["model"]["results"][analysis["model"]["chosen"]]["top10"]["capture"]
    title = f"Donor Retention Lab: briefing to {meta['data_end']}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{escape(title)}</title>
<meta name="description" content="Donor retention briefing: retention, cohorts, RFM segments, lapse-risk model and a ranked call list. Synthetic demo data.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%2314213D'/%3E%3Ccircle cx='24' cy='18' r='4' fill='%23FCA311'/%3E%3C/svg%3E">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to the briefing</a>
{banner}
<div class="wrap">
<header class="masthead">
<div class="brand">{LOGO}<span>Donor Retention Lab</span></div>
<p class="kicker">Briefing for the development team &middot; gifts from {escape(meta["data_start"])} to {escape(meta["data_end"])} &middot; {num(meta["donors"])} donors, {num(meta["gifts"])} gifts</p>
<h1>{pct(k["retention"])} of {y - 1}'s donors gave again in {y}. Here is who is likely to stop next, and who to call first.</h1>
<p class="lede">Calling the donors with the most revenue at risk reaches {pct(analysis["model"]["value_capture"]["Model: risk x giving"]["at"]["10"])} of the giving that lapses, from a list covering 10% of the file. Risk ranking alone finds {pct(cap10)} of lapsing donors in its top 10%.</p>
</header>
<div class="layout">
<nav class="index" aria-labelledby="index-title">
<p class="index-title" id="index-title">In this briefing</p>
<ol>
<li><a href="#retention"><span class="n" aria-hidden="true">1</span>Retention</a></li>
<li><a href="#cohorts"><span class="n" aria-hidden="true">2</span>Cohorts</a></li>
<li><a href="#segments"><span class="n" aria-hidden="true">3</span>Segments</a></li>
<li><a href="#money"><span class="n" aria-hidden="true">4</span>Money</a></li>
<li><a href="#monthly"><span class="n" aria-hidden="true">5</span>Monthly donors</a></li>
<li><a href="#model"><span class="n" aria-hidden="true">6</span>Model</a></li>
<li><a href="#contacts"><span class="n" aria-hidden="true">7</span>Call list</a></li>
<li><a href="#next"><span class="n" aria-hidden="true">8</span>Next steps</a></li>
</ol>
</nav>
<main id="main">
{_kpis(analysis)}
<p class="note narrow-only">On a narrow screen, charts and wide tables scroll sideways inside their frame.</p>
{_retention(analysis)}
{_cohorts(analysis)}
{_segments_channels(analysis)}
{_money(analysis)}
{_survival(analysis)}
{_model(analysis)}
{_contacts(analysis, include_contacts)}
{_next(analysis)}
</main>
</div>
<footer>
<p>Built with donorlab {escape(meta["version"])}. Reproduce: <code>donorlab generate &amp;&amp; donorlab analyze &amp;&amp; donorlab report</code>.
Currency: {escape(meta["currency"])}. Years are calendar years. Source: {escape(meta["source"])}.</p>
<p>{"The data is synthetic and was produced by a seeded generator; no real donor, gift or phone number appears anywhere in this page." if synthetic else "Contains figures derived from real donor data. Review before sharing."}</p>
</footer>
</div>
</body>
</html>
"""


def write_report(analysis_path: Path, out_path: Path, include_contacts: bool | None = None) -> Path:
    analysis = json.loads(Path(analysis_path).read_text())
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_report(analysis, include_contacts), encoding="utf-8")
    return out_path
