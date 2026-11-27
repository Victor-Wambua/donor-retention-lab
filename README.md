# Donor Retention Lab

**Find the donors who are about to stop giving, and decide who to call first.** A small Python toolkit and a one-file briefing for charity development teams.

[![CI](https://github.com/Victor-Wambua/donor-retention-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/Victor-Wambua/donor-retention-lab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![pandas · scikit-learn](https://img.shields.io/badge/stack-pandas%20%C2%B7%20scikit--learn-14213D)

**Live briefing (synthetic data): <https://victor-wambua.github.io/donor-retention-lab/>**

> **Every number in this repo comes from synthetic data.** The donors, gifts and phone numbers are made up by a seeded generator. Results show the pipeline working. They say nothing about how well the model would do on a real donor file.
>
> **Status:** portfolio build. Runs locally and in CI on synthetic data. The Salesforce NPSP loader has been tested only on synthetic data shaped like an NPSP export.

![The briefing: headline, KPIs and the retention chart](docs/screenshots/report-top.png)

## The problem

Charities keep roughly 45 in every 100 donors from one year to the next. Development teams are small. Nobody has time to dig through CRM exports to see who has gone quiet, which acquisition channel is leaking, or whether the second gift is the weak point. So calls and thank-yous go to whoever is top of mind, not to whoever is most likely to leave.

This repo answers one decision: **who do we contact this month, and why?**

## What it does

- **Synthetic data generator.** Seeded, documented, about 8,000 donors over six years: one-off and monthly donors, small mobile-money-style gifts in KES plus corporate and foundation gifts, year-end and school-term seasonality, four acquisition channels, upgrades and downgrades, and a thank-you response time. See [docs/DATA-GENERATOR.md](docs/DATA-GENERATOR.md).
- **NPSP loader.** Maps a Salesforce NPSP Opportunity and Contact export into the internal schema through `config/npsp_mapping.yaml`, with validation and plain error messages. Tested on synthetic NPSP-shaped files only.
- **Retention analytics.** Retention per year (all, new, repeat), cohort retention triangle, LYBUNT and SYBUNT lists, RFM segments, average gift and 24-month value by channel, Kaplan-Meier survival for monthly donors (implemented here, no extra library), and revenue concentration.
- **Lapse-risk model.** Time-based split, logistic regression against gradient boosting against a "longest quiet first" rule, calibration, ROC-AUC, PR-AUC, gains and value-capture curves, bootstrap confidence intervals, and a leakage guard that runs on every analysis.
- **Call list.** `contact_list.csv`: ranked by expected value at risk, with the top three plain-language reasons per donor and a suggested action.
- **Briefing report.** One self-contained HTML file (about 95 KB, inline SVG, system fonts, no scripts, no network). Dark-mode aware and print-friendly.

![Cohort retention triangle](docs/screenshots/cohort-heatmap.png)

![Share of lapsing revenue reached by contacting the top x%](docs/screenshots/value-capture-chart.png)

## Quick start

Needs [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you).

```bash
git clone https://github.com/Victor-Wambua/donor-retention-lab.git
cd donor-retention-lab
uv sync
uv run donorlab generate      # writes data/ (synthetic, seed 42)
uv run donorlab analyze       # writes out/analysis.json and the CSVs
uv run donorlab report        # writes out/report.html
open out/report.html          # macOS; use xdg-open on Linux
```

All three steps take a few seconds. `out/` then holds `report.html`, `contact_list.csv`, `lapse_scores.csv`, `lybunt_sybunt.csv`, `rfm_segments.csv` and `analysis.json`.

Try it on NPSP-shaped files, using the mapping file:

```bash
uv run donorlab generate --format npsp --out data-npsp
uv run donorlab analyze --npsp-opportunities data-npsp/npsp_opportunities.csv \
  --npsp-contacts data-npsp/npsp_contacts.csv --as-of 2025-12-31 --synthetic --out out-npsp
```

An executed walkthrough is in [notebooks/walkthrough.ipynb](notebooks/walkthrough.ipynb) (rebuild with `uv run python notebooks/build_notebook.py`).

## What the synthetic run says

Real numbers from `donorlab analyze` with the default seed. They describe the synthetic file, not donors in general.

| Measure | Result |
| --- | --- |
| Retention 2024 to 2025 | 46.5% (first-year donors 34.9%, repeat donors 58.9%) |
| Monthly donors still giving at 12 months | 65% |
| Top 10% of donors, share of 2025 revenue | 78% |
| Lapse rate in the evaluation set (4,182 active donors) | 63.8% |
| ROC-AUC, logistic regression / gradient boosting / "longest quiet" rule | 0.846 / 0.851 / 0.741 |
| Lapses found by calling the top 10% by risk | 15.0% (random: 10%; ceiling with this base rate: 15.7%) |
| Lapsing revenue reached by the top 10% ranked by risk x giving | 57%, against 49% for "call the biggest donors" and 7% for "longest quiet first" |
| ROC-AUC on one-off donors only | 0.765 (logistic), 0.771 (boosting) |

Two honest readings. First, when 64% of the file lapses, plain risk ranking has little room at the top, so the value view matters more than AUC. Second, at a call list of about 2% of the file, risk x giving does no better than calling the biggest donors. The model adds most in the middle of the file. See [docs/CASE-STUDY.md](docs/CASE-STUDY.md).

## How it works

```mermaid
flowchart LR
  A[donorlab generate<br/>seeded synthetic history] --> D[(donors + gifts<br/>internal schema)]
  N[Salesforce NPSP export<br/>+ npsp_mapping.yaml] --> L[loader and validation] --> D
  D --> R[retention · cohorts · RFM<br/>channels · survival · concentration]
  D --> F[point-in-time features<br/>as of cutoff T] --> M[lapse model<br/>train earlier cutoffs<br/>evaluate later cutoff]
  G{{leakage guard}} -.-> F
  R --> J[analysis.json]
  M --> J
  M --> C[contact_list.csv]
  J --> H[report.html]
```

Design decisions, in short (full reasoning in the case study):

- **Time-based split, not a random one.** Features are computed as of a cutoff date from information available that day. Training label windows must close before the evaluation cutoff, or the split is refused.
- **Thank-you dates count only once known.** A thank-you sent after the cutoff is invisible at the cutoff, even though the gift is older.
- **Interpretable first.** Logistic regression is chosen unless boosting beats it by more than 0.005 ROC-AUC. Reasons per donor come from its coefficients.
- **Rank by value at risk, not risk alone.** Calls go to donors who are likely to leave and worth keeping. Corporate donors are capped at 20 on the list because a relationship manager handles them.
- **Own SVG charts.** The report styles charts with CSS variables, so one file follows light mode, dark mode and print.
- **Money is whole shillings (integers).** No floats for amounts.

### RFM segments

Each donor is scored 1 to 5 on recency, frequency (distinct gift months) and money over the last 24 months, by percentile rank. Ties share a score, so row order never matters. FM is the mean of the frequency and money scores. Rules apply top to bottom:

| Segment | Rule |
| --- | --- |
| Lapsed | no gift in the last 24 months |
| New | first gift within the last 12 months |
| Champions | R >= 4 and FM >= 4 |
| Loyal | R >= 3 and FM >= 3 |
| At risk | R <= 2 and FM >= 3 |
| Occasional | R >= 3 and FM < 3 |
| Hibernating | R <= 2 and FM < 3 |

## Design notes

The briefing is built to be read and printed, not to look like a dashboard.

- Wide screens get a sticky section index on the left and figures wider than the prose. Prose stays near 70 characters a line. Two charts sit side by side from 1100 px.
- Headline figures are a ruled list, number first. Tables have captions, row headers and a keyboard-focusable scroll frame with a sticky first column. The call list stacks into labelled rows on phones.
- Every chart has an accessible name and description, a legend that does not rely on colour alone (hatching, dash patterns, marker shapes), and a collapsed table with the same numbers.
- Text is at least 14 px and at least 4.5:1 contrast in light and dark. Print removes the index and avoids splitting charts and tables.

## Testing

```bash
uv run pytest             # 50 tests, about 10 seconds, offline
uv run ruff check . && uv run ruff format --check .
```

50 tests pass. They cover: generator determinism (same seed, same bytes) and invariants (positive integer amounts, acknowledgements never before the gift or after the extract date, one monthly gift per month); retention, cohort and LYBUNT/SYBUNT results against hand-computed fixtures; RFM scoring and segment rules; Kaplan-Meier against a hand-computed example; concentration; the leakage guard (scrambling the future leaves features unchanged, a deliberately leaky feature builder is caught, overlapping train and evaluation windows are refused, late thank-yous are ignored); the NPSP mapper (round trip against internal data and its validation failures (missing column, bad date, bad or negative amount, gift with no contact, contact missing from the file)); and CLI smoke tests, including a check that the report makes no network references. CI also builds the report on every push.

## Project layout

```
src/donorlab/
  synth.py        seeded generator + NPSP-shaped writer
  schema.py       internal schema and validation
  npsp.py         NPSP loader driven by config/npsp_mapping.yaml
  retention.py    retention, cohorts, LYBUNT/SYBUNT
  rfm.py          RFM scoring and segments
  value.py        channel value, concentration, seasonality
  survival.py     Kaplan-Meier for monthly donors
  features.py     point-in-time features, labels, leakage guard
  model.py        time-split training and evaluation
  contacts.py     scoring, reasons, ranked call list
  pipeline.py     runs everything, writes analysis.json and CSVs
  svgcharts.py    dependency-free SVG charts
  report.py       the HTML briefing (report_css.py: styles)
  cli.py          donorlab generate | analyze | report
config/npsp_mapping.yaml
tests/            50 tests
notebooks/        executed walkthrough
docs/             CASE-STUDY.md, DATA-GENERATOR.md, screenshots
```

## Configuration

| Option | Command | Default |
| --- | --- | --- |
| Seed, donor count, output format (`internal` or `npsp`) | `generate --seed --donors --format` | 42, 8000, internal |
| Data folder, or NPSP files and mapping | `analyze --data` or `--npsp-opportunities --npsp-contacts --mapping` | `data`, `config/npsp_mapping.yaml` |
| Extract date | `analyze --as-of` | inferred: if the last gift is in December, the year is treated as complete |
| Call list length | `analyze --top` | 100 |
| Label non-demo data as synthetic | `analyze --synthetic` | off |
| Show donor names in the report | `report --include-contacts` / `--no-contacts` | shown only for synthetic data |

For real data the report leaves donor names out by default, because the page may be shared. Keep exports of donor data on controlled devices.

## Status and roadmap

Portfolio build. Works end to end on synthetic data. Known limits:

- Nothing here has been run on real donor data. The NPSP mapping is a reasonable guess at common field names (`CloseDate`, `Amount`, `StageName`, `npe03__Recurring_Donation__c`, `npsp__Acknowledgment_Date__c`), not a tested integration. Organisation accounts are simplified to one donor row.
- The model partly rediscovers rules put into the generator, including the thank-you effect.
- The first data year cannot tell new donors from existing ones, so its cohort is treated as new.
- Retention counts calendar years, not 12-month windows from each donor's gift.

Next steps: validate the loader against a real (anonymised) NPSP export; add a hold-out comparison so the effect of calling can be measured; support 12-month rolling retention; add a Salesforce report that exports the call list back as tasks; track model drift over time.

## Author

Built by Victor Wambua. [Portfolio](https://victor-wambua.github.io/victor-portfolio/) · [case studies](https://github.com/Victor-Wambua/case-studies)

MIT licensed. See [LICENSE](LICENSE).
