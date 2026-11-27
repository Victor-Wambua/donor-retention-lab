# Case study: Donor Retention Lab

*Written by Victor Wambua. Portfolio build on synthetic data.*

## The problem

I work for a children's charity in Nairobi and manage the Salesforce NPSP org behind our fundraising. The pattern in our sector is familiar: charities keep roughly 45 in 100 donors from one year to the next, and for first-time donors it is much worse. The development team is small. To find out who has gone quiet, someone exports Opportunities to a spreadsheet, filters by date, and does what they can between events and reports. Most of the time the list of "who should we call" is whoever comes to mind.

The decision I wanted to change is narrow: **who gets a personal contact this month, and what do we say?** Everything else in the repo (cohorts, RFM, survival) exists to support or sanity-check that decision.

## Goals and non-goals

Goals: a repeatable pipeline from a CRM export to a ranked list with reasons a human can read; honest evaluation; a briefing the team will actually open.

Non-goals: predicting a donor's exact gift, scoring prospects who have never given, or automating contact. A person reads every row before anyone is contacted. I also did not try to prove that calling donors raises retention. That needs an experiment, not a model.

## What I built

A Python package, `donorlab`, with three commands: `generate` (synthetic history), `analyze` (analytics, model, call list) and `report` (one HTML file). A loader maps an NPSP Opportunity and Contact export into an internal two-table schema.

![Briefing top](screenshots/report-top.png)

The analyses are the standard ones a fundraiser expects: retention per year split new and repeat, a cohort triangle, LYBUNT and SYBUNT lists, RFM segments, value by acquisition channel, Kaplan-Meier survival for monthly donors, and revenue concentration. The model predicts, for each donor active in the last 24 months, whether they make no gift in the next 12.

## Why the data is synthetic, and what that limits

I will not put a real donor file in a public repo, so the data is generated. That has a cost I want to state plainly: **a model that scores well on synthetic data proves the pipeline works, not that the model works.** The generator contains rules (monthly donors rarely cancel, slow thank-yous reduce renewal, December is big). The model finds those rules and reports them back. The thank-you effect in the report is a good example: I built it in, and the model dutifully "discovers" it.

So the numbers I report (ROC-AUC 0.846 for logistic regression, 0.851 for gradient boosting) are evidence of a correct pipeline and nothing more. I made the generation process explicit and wrote it down in [DATA-GENERATOR.md](DATA-GENERATOR.md) so anyone can see which findings are assumptions. I also kept a hidden engagement variable out of the model so accuracy is capped, and I report AUC on one-off donors only (0.765), because the monthly-donor flag does a lot of the work in the full set.

## Design decisions and trade-offs

**1. Time-based split, with features frozen at a cutoff.** A random split lets the model see 2025 behaviour while predicting 2025. I compute every feature as of a cutoff date and score it on the 12 months that follow. Training uses the 2022 and 2023 year-ends; evaluation uses 2024. The alternative, a random 80/20 split, would have produced a higher and meaningless score. `check_split` refuses a configuration where a training label window runs past the evaluation cutoff.

**2. Leakage pitfalls I designed against.** The obvious one is using gifts after the cutoff. The subtle one is thank-you dates. A gift on 20 December may be thanked on 10 January. A CRM export taken in February shows that date. On 31 December the donor was still waiting. If the feature uses the January date, it knows something the team did not. Features here only use an acknowledgement dated on or before the cutoff. A test pins this down, and a second test deliberately builds a feature function that peeks and checks the guard catches it.

**3. Logistic regression first, boosting only if it clearly wins.** Gradient boosting scored 0.851 and logistic 0.846. That gap is inside the bootstrap interval, so I kept the logistic model. The coefficients turn directly into the reasons on the call list ("no gift for 14 months", "latest gift 40% below earlier gifts"), and a development officer can argue with them. A black box with a 0.005 better AUC would not be worth the loss.

**4. Why lift and value matter more than AUC for a small team's list.** AUC says how well the model orders all donors. A team calls perhaps 100 people a month, so what matters is what the top of the list contains. But here the file has a 64% lapse rate, which caps lift at the top 10% near 1.57x; the model reaches 1.50x. When most donors are leaving, finding lapses is easy and not very useful. The useful question is *which lapses are worth preventing*. So I rank by expected value at risk (risk times average yearly giving) and measure the share of lapsing revenue reached. Calling the top 10% that way reaches 57% of the revenue that lapses, against 49% for "call the biggest donors" and 7% for "call whoever has been quiet longest". At a list of 2% of the file, risk times giving did no better than simply calling the biggest donors (35% for both). The model earns its keep in the middle of the file, which is a more modest claim than the headline AUC suggests, and I left it in the report.

**5. Corporate donors are not in the call queue.** Ranking by value pushed 100,000-shilling foundations to the top, with sensible reasons and the wrong owner. A relationship manager, not a phone queue, should own them. The list caps institutional donors at 20 and drops anyone under a 30% risk score, so nobody is called because they give a lot but are in no danger of leaving.

**6. Kaplan-Meier written by hand.** I considered `lifelines` but it was one more dependency for a 30-line estimator, and I could check my implementation against a hand-computed example in a test. Monthly donors still giving at the end of the data are censored, not counted as lost. Treating them as lost would understate survival.

## How it is kept correct and safe

- **Tests.** 50 pytest tests, offline. Retention, cohort and LYBUNT figures are checked against small fixtures I computed by hand. The generator is tested for determinism and invariants. The mapper is tested against its own round trip and against bad input: a missing column, a bad date, a negative amount, a gift with no contact, a contact missing from the file.
- **Failure modes.** The loader names the column and the first bad value. Unmapped lead sources are counted and reported, never dropped silently. Labels need a full 12 months of follow-up or the run stops, so "no gift yet" is not read as "lapsed".
- **Privacy.** For non-synthetic data, the report leaves out names and phone numbers unless asked. Exports stay on controlled devices. The model uses giving behaviour and acquisition channel only.
- **Ethics.** A score is a prompt for a person to look. People who are likely to leave may be in difficulty: a falling gift after a bereavement or job loss calls for a kind note, not a harder ask. Do not over-contact. Respect opt-outs and Kenya's Data Protection Act 2019. Review the reasons before anyone is called, and watch whether the list concentrates on a group for reasons unrelated to giving.

## What I would do differently, and what is next

I would first run the loader on a real, anonymised NPSP export. Field names differ between orgs, organisation accounts are more complicated than the one-row-per-donor shortcut here, and recurring donations in NPSP create their own Opportunities in ways my synthetic file only approximates.

Second, add a measurement plan. Hold back a random tenth of the call list and compare giving after six months. Without a comparison group, nobody can tell whether calling helped or the model just picked donors who would have stayed.

Third, 12-month rolling retention instead of calendar years, and a drift check so the model is re-fitted when thank-you speed or channel mix changes. A staffing gap in my generator's 2022 shows how a process change can shift behaviour.

## Status

Portfolio build, working end to end on synthetic data. Everything quoted comes from runs of this repo with seed 42. Mocked or unverified: the NPSP integration (tested only on NPSP-shaped synthetic files), and every claim about real donor behaviour.
