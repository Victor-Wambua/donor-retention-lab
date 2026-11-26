# How the synthetic data is generated

**All data produced by `donorlab generate` is synthetic.** No real donor, charity, gift or phone number is involved. Names are random pairs from a short list of Kenyan-flavoured first names and surnames, and phone numbers are `+254700` followed by a sequence number.

The process is written down so that model output can be checked against it. The same text sits at the top of `src/donorlab/synth.py`, which is the source of truth. Every coefficient below is an **assumption I chose**, not an estimate from real donors.

## Shape of the file

- 72 months (Jan 2020 to Dec 2025), about 8,000 donors, about 36,000 gifts with the default seed 42.
- Amounts are whole Kenya shillings. A donor's first gift is log-normal around a channel median (online campaign 1,000, events 2,500, referral 1,500, school drive 500), rounded to KES 50.
- About 1.5% of donors are institutional (corporate or foundation): median gift KES 100,000, rounded to KES 5,000.
- Acquisition grows year by year (12%, 15%, 17%, 18%, 19%, 19% of donors). Channels: online 34%, events 26%, referral 20%, school drive 20% of individuals.
- Each donor has a hidden "engagement" score, drawn from a standard normal. It affects giving and is never given to the model. This is why no model can be perfect.

## One-off donors

Once a year a returning donor decides whether to give again:

```
logit P(give) = base[channel]
              + 0.30 * ln(last gift / channel median)
              + 0.45 * min(years given - 1, 3)
              + gap term (+1.0 gave last year, 0.0 two years ago, -0.8 longer)
              + 0.90 * ln(last gift / the gift before it)        a downgrade hurts
              - 0.04 * (days to thank-you for the last gift - 6) slow thanks hurts
              - 0.45 * (last gift never acknowledged)
              + 0.55 * engagement
              + year shock (normal, sd 0.12)
```

Channel intercepts: online -2.15, events -1.85, referral -1.45, school drive -2.05, institutional +0.55.

The gift month follows the donor's habit month plus jitter. Each year a returning donor upgrades (12%), downgrades (10%) or drifts slightly. A donor may also make up to two extra gifts in a year.

## Monthly donors

Roughly 30% of online donors and 6 to 14% of the others give monthly (about 16% of all donors). They give every month until they cancel:

```
lambda = base[channel] * exp(0.20 * size - 0.40 * engagement + 0.012 * (first thank-you days - 6))
         * tenure multiplier (2.0 under 3 months, 1.4 under 6, 1.0 under 12, 0.65 after)
         * season (1.6 January, 1.3 May and September, 0.8 December)
         * 1.9 for six months after a downgrade
P(cancel this month) = 1 - exp(-lambda)
```

A monthly donor also misses a payment 1.5% of months and carries on. Each January a donor with six or more months of tenure upgrades (6%) or downgrades (5%).

## Seasonality

December carries about 2.3x an average month of one-off gifts. January, May and September are weak (school terms start and fees are due). Events pull gifts into March and October, school drives into February, June and September.

## Thank-you response time

Every one-off gift, and the first gift of each monthly donor, gets a log-normal delay (median 6 days). Delays are 1.8x in December and 1.6x in January, and 3x during a made-up staffing gap from April to September 2022. About 4% of gifts are never acknowledged. Acknowledgements dated after the extract date are blanked, as a real export would show.

**The effect of slow thank-yous on retention is built in.** The model finds it because it is there. Do not read it as evidence about real donors.

## What it is for, and not for

Good for testing the pipeline, showing the report and exercising the leakage guard. Not good for anything that needs real donor behaviour: churn rates, uplift from calling, or model accuracy on a real file. The default seed gives about 46% retention and 35% / 59% for new / repeat donors, in the neighbourhood of figures charities commonly report. That was tuned by hand and is not a calibration.

## Determinism

Same seed, same files, byte for byte, across runs and hash seeds. A test checks this.
