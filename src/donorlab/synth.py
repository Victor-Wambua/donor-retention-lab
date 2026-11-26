"""Seeded synthetic donor-history generator.

SYNTHETIC DATA. Nothing here describes a real charity, donor or phone number. The generator
exists so the analytics and the lapse-risk model can be built, tested and demonstrated without
touching anyone's personal data. A model that scores well on this data proves the pipeline
works. It does not prove the model would work on a real donor file.

The generating process (explicit on purpose, so model output can be checked against it)
======================================================================================
Time: 72 calendar months (default Jan 2020 to Dec 2025). Amounts are whole Kenya shillings.

Donors. ``n_donors`` donors are acquired across the window (acquisition volume grows each
year). Each gets an acquisition channel (online_campaign, events, referral, school_drive;
about 1.5% are institutional: corporate or foundation donors) and a hidden "engagement" score
``a ~ N(0, 1)`` that the model never sees. Engagement is why no model can be perfect.

Amounts. First-gift size is log-normal around a channel median (mobile-money style: small,
rounded to KES 50). Institutional gifts are log-normal around KES 100,000.

Two kinds of donor
------------------
One-off donors decide once per calendar year whether to give again::

    logit P(give in year y) = base[channel]
                              + 0.30 * ln(last_gift / channel_median)
                              + 0.45 * min(years_given - 1, 3)
                              + gap term   (+1.0 gave last year, 0.0 two years ago, -0.8 older)
                              + 0.90 * ln(last_gift / gift_before_that)   (downgrade hurts)
                              - 0.04 * (days_to_thank_you_for_last_gift - 6)   (slow thanks hurts)
                              - 0.45 * (last gift never acknowledged)
                              + 0.55 * a   (hidden engagement)
                              + year_shock  (N(0, 0.12))

Gift month follows the donor's habit month (drawn from the seasonal profile) plus jitter.
Seasonality: December is roughly double an average month; January, May and September (school
terms start, fees due in Kenya) are weak. A gift can also be accompanied by 0 to 2 extra gifts.
Each year a returning donor upgrades (12%), downgrades (10%) or drifts slightly.

Monthly (recurring) donors give every month until they cancel. Monthly cancellation hazard::

    lambda = base[channel] * exp(0.20 * z_size - 0.40 * a + 0.012 * (first_thank_you_days - 6))
             * tenure_multiplier (2.0 under 3 months, 1.4 under 6, 1.0 under 12, 0.65 after)
             * season (x1.6 January, x1.3 May and September, x0.8 December)
             * 1.9 for 6 months after a downgrade
    P(cancel this month) = 1 - exp(-lambda)

plus a 1.5% chance each month of a missed payment (the donor stays on). Each January a
recurring donor with 6+ months of tenure upgrades (6%) or downgrades (5%).

Thank-you response time. Every one-off gift (and the first gift of each monthly donor) gets a
log-normal thank-you delay (median 6 days), slower in December/January and during a staffing
gap in Apr to Sep 2022. About 4% of gifts are never acknowledged. Acknowledgement dates after
the extract date are blanked, as a real export would be.

The thank-you effect on retention is BUILT INTO this generator. It is an assumption, not a
finding. The same goes for every coefficient above.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .schema import SYNTHETIC_BANNER

INDIVIDUAL_CHANNELS = ["online_campaign", "events", "referral", "school_drive"]
CHANNEL_MIX = np.array([0.34, 0.26, 0.20, 0.20])
MEDIAN_GIFT = {
    "online_campaign": 1000,
    "events": 2500,
    "referral": 1500,
    "school_drive": 500,
    "institutional": 100_000,
}
P_RECURRING = {"online_campaign": 0.30, "events": 0.06, "referral": 0.14, "school_drive": 0.08}
# Intercept of the yearly give-again logit, per channel.
ONEOFF_BASE = {
    "online_campaign": -2.15,
    "events": -1.85,
    "referral": -1.45,
    "school_drive": -2.05,
    "institutional": 0.55,
}
# Monthly cancellation hazard before multipliers.
RECURRING_BASE = {
    "online_campaign": 0.026,
    "events": 0.018,
    "referral": 0.014,
    "school_drive": 0.022,
}
# Jan..Dec. December is the year-end giving peak; Jan, May, Sep are school-fees months.
SEASON = np.array([0.60, 0.90, 1.00, 1.00, 0.70, 0.95, 1.00, 0.90, 0.65, 1.00, 1.25, 2.30])
CHANNEL_SEASON = {
    "online_campaign": {10: 1.5, 11: 1.8, 3: 1.2},
    "events": {2: 2.0, 9: 2.2},
    "referral": {},
    "school_drive": {1: 2.0, 5: 1.8, 9: 1.6},
    "institutional": {2: 1.5, 11: 2.0},
}
ACQUISITION_YEAR_WEIGHTS = np.array([0.12, 0.15, 0.17, 0.18, 0.19, 0.19])

FIRST_NAMES = [
    "Wanjiru",
    "Otieno",
    "Achieng",
    "Kamau",
    "Mwangi",
    "Njeri",
    "Kiprop",
    "Chebet",
    "Mutiso",
    "Naliaka",
    "Odhiambo",
    "Wafula",
    "Akinyi",
    "Barasa",
    "Kiptoo",
    "Nyambura",
    "Omondi",
    "Atieno",
    "Karanja",
    "Wambui",
    "Mutua",
    "Nekesa",
    "Ochieng",
    "Jepkosgei",
    "Kilonzo",
    "Adhiambo",
    "Macharia",
    "Wairimu",
    "Simiyu",
    "Cherono",
]
LAST_NAMES = [
    "Kariuki",
    "Onyango",
    "Njoroge",
    "Kimani",
    "Wekesa",
    "Rotich",
    "Mbugua",
    "Owino",
    "Kamande",
    "Mwenda",
    "Ndegwa",
    "Koech",
    "Mulwa",
    "Otiende",
    "Gathogo",
    "Munyao",
    "Wanyama",
    "Kibet",
    "Maina",
    "Okello",
    "Chege",
    "Langat",
    "Muriithi",
    "Odera",
    "Nzioka",
    "Kosgei",
    "Githinji",
    "Anyango",
    "Waweru",
    "Mutiso",
]
ORG_WORDS = [
    "Acacia",
    "Baobab",
    "Savanna",
    "Kilele",
    "Pwani",
    "Mto",
    "Jua",
    "Nyota",
    "Msitu",
    "Bonde",
    "Safari",
    "Rift",
    "Tembo",
    "Simba",
    "Maji",
    "Upepo",
]
ORG_SUFFIX = ["Foundation", "Holdings Ltd", "Trust", "Group Ltd", "Fund", "Industries Ltd"]


@dataclass(frozen=True)
class SynthConfig:
    seed: int = 42
    n_donors: int = 8000
    start_year: int = 2020
    n_years: int = 6
    institutional_share: float = 0.015

    @property
    def end_date(self) -> pd.Timestamp:
        return pd.Timestamp(year=self.start_year + self.n_years - 1, month=12, day=31)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def _round_to(x: np.ndarray, step: int, floor: int) -> np.ndarray:
    return np.maximum(floor, (np.round(x / step) * step)).astype(np.int64)


def _month_weights(channel: str) -> np.ndarray:
    w = SEASON.copy()
    for month, mult in CHANNEL_SEASON[channel].items():
        w[month] *= mult
    return w / w.sum()


def _thank_you_days(
    month_idx: np.ndarray, rng: np.random.Generator, cfg: SynthConfig
) -> np.ndarray:
    """Days from gift to acknowledgement; NaN where the gift is never acknowledged."""
    month_of_year = month_idx % 12
    mult = np.ones(len(month_idx))
    mult[month_of_year == 11] = 1.8
    mult[month_of_year == 0] = 1.6
    gap_start = (2022 - cfg.start_year) * 12 + 3  # Apr 2022
    gap_end = (2022 - cfg.start_year) * 12 + 8  # Sep 2022
    mult[(month_idx >= gap_start) & (month_idx <= gap_end)] *= 3.0
    days = np.minimum(90.0, np.round(6.0 * mult * rng.lognormal(0.0, 0.7, len(month_idx))))
    days[rng.random(len(month_idx)) < 0.04] = np.nan
    return days


def _to_dates(year: np.ndarray, month: np.ndarray, day: np.ndarray) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.to_datetime({"year": year, "month": month + 1, "day": day}))


def _day_of_month(n: int, rng: np.random.Generator) -> np.ndarray:
    """Day 1..28 with a pay-day bump on 24..28 (mobile-money gifts cluster after salary)."""
    w = np.ones(28)
    w[23:28] = 2.5
    return rng.choice(np.arange(1, 29), size=n, p=w / w.sum())


def generate(cfg: SynthConfig | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return ``(donors, gifts)`` DataFrames in the internal schema. Deterministic for a seed."""
    cfg = cfg or SynthConfig()
    n_months = cfg.n_years * 12
    root = np.random.SeedSequence(cfg.seed)
    r_donor, r_oneoff, r_recur = (np.random.default_rng(s) for s in root.spawn(3))

    # ---- donors -----------------------------------------------------------------------
    n = cfg.n_donors
    n_inst = round(n * cfg.institutional_share)
    channels = np.concatenate(
        [
            r_donor.choice(INDIVIDUAL_CHANNELS, size=n - n_inst, p=CHANNEL_MIX),
            np.full(n_inst, "institutional"),
        ]
    )
    acq_year = r_donor.choice(
        cfg.n_years,
        size=n,
        p=ACQUISITION_YEAR_WEIGHTS[: cfg.n_years] / ACQUISITION_YEAR_WEIGHTS[: cfg.n_years].sum(),
    )
    acq_moy = np.zeros(n, dtype=int)
    for ch in sorted(set(channels)):
        idx = np.where(channels == ch)[0]
        acq_moy[idx] = r_donor.choice(12, size=len(idx), p=_month_weights(ch))
    acq_day = _day_of_month(n, r_donor)
    engagement = r_donor.normal(0.0, 1.0, n)
    median = np.array([MEDIAN_GIFT[c] for c in channels], dtype=float)
    sigma = np.where(channels == "institutional", 0.9, 0.6)
    raw_amount = median * np.exp(0.25 * engagement) * r_donor.lognormal(0.0, 1.0, n) ** sigma
    base_amount = np.where(
        channels == "institutional",
        _round_to(raw_amount, 5000, 20_000),
        _round_to(raw_amount, 50, 50),
    )
    p_rec = np.array([P_RECURRING.get(c, 0.0) for c in channels])
    is_monthly = r_donor.random(n) < p_rec
    habit_moy = np.zeros(n, dtype=int)
    for ch in sorted(set(channels)):
        idx = np.where(channels == ch)[0]
        habit_moy[idx] = r_donor.choice(12, size=len(idx), p=_month_weights(ch))

    # Donor ids follow acquisition order (ties broken by the random draw order).
    order = np.lexsort((acq_day, acq_moy, acq_year))
    rank = np.empty(n, dtype=int)
    rank[order] = np.arange(n)
    donor_id = np.array([f"D{r + 1:05d}" for r in rank])

    rec_rows: list[tuple] = []  # (donor_idx, month_idx, day, amount, is_rec, rec_id, thanks_days)
    one_rows: list[tuple] = []

    # ---- one-off donors (and institutional) -------------------------------------------
    oneoff = np.where(~is_monthly)[0]
    last_year = np.full(n, -1)
    years_given = np.zeros(n, dtype=int)
    amt_last = base_amount.astype(float).copy()
    amt_prev = base_amount.astype(float).copy()
    thanks_last = np.full(n, np.nan)
    thanked_last = np.ones(n, dtype=bool)
    year_shock = r_oneoff.normal(0.0, 0.12, cfg.n_years)
    base_logit = np.array([ONEOFF_BASE[c] for c in channels])

    def emit_oneoff(idx: np.ndarray, month_idx: np.ndarray, day: np.ndarray, amount: np.ndarray):
        thanks = _thank_you_days(month_idx, r_oneoff, cfg)
        for i, m, d, a, t in zip(idx, month_idx, day, amount, thanks, strict=True):
            one_rows.append((i, int(m), int(d), int(a), False, None, t))
        return thanks

    for k in range(cfg.n_years):
        # new donors: first gift on the acquisition date
        new = oneoff[acq_year[oneoff] == k]
        if len(new):
            m_idx = k * 12 + acq_moy[new]
            th = emit_oneoff(new, m_idx, acq_day[new], base_amount[new])
            last_year[new] = k
            years_given[new] = 1
            thanks_last[new] = th
            thanked_last[new] = ~np.isnan(th)
        # returning donors decide whether to give this year
        ret = oneoff[(acq_year[oneoff] < k)]
        if len(ret):
            gap = k - last_year[ret]
            gap_term = np.where(gap == 1, 1.0, np.where(gap == 2, 0.0, -0.8))
            z = np.clip(np.log(amt_last[ret] / median[ret]), -2, 2)
            trend = np.clip(np.log(amt_last[ret] / amt_prev[ret]), -1, 1)
            th = np.nan_to_num(np.minimum(thanks_last[ret], 60.0), nan=6.0)
            eta = (
                base_logit[ret]
                + 0.30 * z
                + 0.45 * np.minimum(years_given[ret] - 1, 3)
                + gap_term
                + 0.90 * trend
                - 0.04 * (th - 6.0)
                - 0.45 * (~thanked_last[ret])
                + 0.55 * engagement[ret]
                + year_shock[k]
            )
            gives = r_oneoff.random(len(ret)) < _sigmoid(eta)
            giver = ret[gives]
            if len(giver):
                u = r_oneoff.random(len(giver))
                drift = r_oneoff.lognormal(0.0, 0.12, len(giver))
                mult = np.where(
                    u < 0.12,
                    r_oneoff.uniform(1.2, 2.0, len(giver)),
                    np.where(u < 0.22, r_oneoff.uniform(0.45, 0.8, len(giver)), drift),
                )
                new_amt = amt_last[giver] * mult
                new_amt = np.where(
                    channels[giver] == "institutional",
                    _round_to(new_amt, 5000, 20_000),
                    _round_to(new_amt, 50, 50),
                )
                moy = (
                    habit_moy[giver] + np.round(r_oneoff.normal(0, 1.2, len(giver))).astype(int)
                ) % 12
                th2 = emit_oneoff(giver, k * 12 + moy, _day_of_month(len(giver), r_oneoff), new_amt)
                amt_prev[giver] = amt_last[giver]
                amt_last[giver] = new_amt
                last_year[giver] = k
                years_given[giver] += 1
                thanks_last[giver] = th2
                thanked_last[giver] = ~np.isnan(th2)
        # extra gifts in the same year (0 to 2), only after the first gift in the acquisition year
        gave_now = oneoff[last_year[oneoff] == k]
        if len(gave_now):
            lam = np.where(channels[gave_now] == "events", 0.30, 0.15)
            n_extra = np.minimum(2, r_oneoff.poisson(lam))
            for j in (1, 2):
                sel = gave_now[n_extra >= j]
                if not len(sel):
                    continue
                lo = np.where(acq_year[sel] == k, acq_moy[sel], 0)
                moy = (lo + (r_oneoff.random(len(sel)) * (12 - lo)).astype(int)).clip(0, 11)
                amt = np.where(
                    channels[sel] == "institutional",
                    _round_to(amt_last[sel] * r_oneoff.uniform(0.3, 0.8, len(sel)), 5000, 20_000),
                    _round_to(amt_last[sel] * r_oneoff.uniform(0.4, 1.0, len(sel)), 50, 50),
                )
                emit_oneoff(sel, k * 12 + moy, _day_of_month(len(sel), r_oneoff), amt)

    # ---- monthly (recurring) donors ----------------------------------------------------
    monthly = np.where(is_monthly)[0]
    start = acq_year[monthly] * 12 + acq_moy[monthly]
    m_amt = _round_to(base_amount[monthly] * 0.5, 50, 100).astype(float)
    m_med = median[monthly] * 0.5
    m_eng = engagement[monthly]
    m_base = np.array([RECURRING_BASE[c] for c in channels[monthly]])
    m_day = np.minimum(acq_day[monthly], 28)
    m_active = np.zeros(len(monthly), dtype=bool)
    m_thanks = np.full(len(monthly), 6.0)
    m_down_until = np.full(len(monthly), -1)
    m_rec_id = np.array([f"RD-{i + 1:06d}" for i in range(len(monthly))])
    for m in range(n_months):
        moy = m % 12
        starting = start == m
        if starting.any():
            idx = np.where(starting)[0]
            th = _thank_you_days(np.full(len(idx), m), r_recur, cfg)
            m_thanks[idx] = np.nan_to_num(np.minimum(th, 60.0), nan=40.0)
            m_active[idx] = True
            for j, t in zip(idx, th, strict=True):
                rec_rows.append((monthly[j], m, int(m_day[j]), int(m_amt[j]), True, m_rec_id[j], t))
        running = m_active & (start < m)
        if not running.any():
            continue
        idx = np.where(running)[0]
        tenure = m - start[idx]
        if moy == 0:  # January review of the monthly amount
            elig = tenure >= 6
            u = r_recur.random(len(idx))
            up = elig & (u < 0.06)
            down = elig & (u >= 0.06) & (u < 0.11)
            m_amt[idx[up]] = _round_to(
                m_amt[idx[up]] * r_recur.uniform(1.25, 2.0, up.sum()), 50, 100
            )
            m_amt[idx[down]] = _round_to(
                m_amt[idx[down]] * r_recur.uniform(0.5, 0.8, down.sum()), 50, 100
            )
            m_down_until[idx[down]] = m + 6
        tmult = np.where(
            tenure < 3, 2.0, np.where(tenure < 6, 1.4, np.where(tenure < 12, 1.0, 0.65))
        )
        season = {0: 1.6, 4: 1.3, 8: 1.3, 11: 0.8}.get(moy, 1.0)
        z = np.clip(np.log(m_amt[idx] / m_med[idx]), -2, 2)
        lam = (
            m_base[idx]
            * np.exp(0.20 * z - 0.40 * m_eng[idx] + 0.012 * (m_thanks[idx] - 6.0))
            * tmult
            * season
            * np.where(m_down_until[idx] >= m, 1.9, 1.0)
        )
        cancel = r_recur.random(len(idx)) < (1.0 - np.exp(-lam))
        m_active[idx[cancel]] = False
        stay = idx[~cancel]
        missed = r_recur.random(len(stay)) < 0.015
        for j in stay[~missed]:
            rec_rows.append(
                (monthly[j], m, int(m_day[j]), int(m_amt[j]), True, m_rec_id[j], np.nan)
            )

    # ---- assemble ---------------------------------------------------------------------
    cols = ["i", "month_idx", "day", "amount", "is_recurring", "recurring_id", "thanks_days"]
    gifts = pd.DataFrame(one_rows + rec_rows, columns=cols)
    gifts["gift_date"] = _to_dates(
        cfg.start_year + gifts["month_idx"].to_numpy() // 12,
        gifts["month_idx"].to_numpy() % 12,
        gifts["day"].to_numpy(),
    )
    gifts["donor_id"] = donor_id[gifts["i"].to_numpy()]
    gifts["acknowledged_date"] = gifts["gift_date"] + pd.to_timedelta(
        gifts["thanks_days"], unit="D"
    )
    # An export taken on the extract date cannot contain later acknowledgements.
    gifts.loc[gifts["acknowledged_date"] > cfg.end_date, "acknowledged_date"] = pd.NaT
    gifts = gifts.sort_values(["gift_date", "donor_id", "amount"], kind="stable").reset_index(
        drop=True
    )
    gifts["gift_id"] = [f"G{i + 1:06d}" for i in range(len(gifts))]
    gifts = gifts[
        [
            "gift_id",
            "donor_id",
            "gift_date",
            "amount",
            "is_recurring",
            "recurring_id",
            "acknowledged_date",
        ]
    ]

    rng_names = np.random.default_rng(root.spawn(1)[0])
    is_inst = channels == "institutional"
    names = np.where(
        is_inst,
        [
            f"{ORG_WORDS[a]} {ORG_SUFFIX[b]}"
            for a, b in zip(
                rng_names.integers(0, len(ORG_WORDS), n),
                rng_names.integers(0, len(ORG_SUFFIX), n),
                strict=True,
            )
        ],
        [
            f"{FIRST_NAMES[a]} {LAST_NAMES[b]}"
            for a, b in zip(
                rng_names.integers(0, len(FIRST_NAMES), n),
                rng_names.integers(0, len(LAST_NAMES), n),
                strict=True,
            )
        ],
    )
    donors = pd.DataFrame(
        {
            "donor_id": donor_id,
            "name": names,
            # Obviously fake: +254 700 then the donor's sequence number.
            "phone": [f"+254700{r + 1:06d}" for r in rank],
            "channel": channels,
            "donor_type": np.where(is_inst, "organisation", "individual"),
        }
    ).sort_values("donor_id")
    return donors.reset_index(drop=True), gifts


# ---- writers ---------------------------------------------------------------------------

NPSP_LEAD_SOURCE = {
    "online_campaign": "Web",
    "events": "Event",
    "referral": "Referral",
    "school_drive": "School Drive",
    "institutional": "Partner",
}


def write_internal(
    donors: pd.DataFrame, gifts: pd.DataFrame, out_dir: Path, cfg: SynthConfig
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    donors.to_csv(out_dir / "donors.csv", index=False)
    gifts.to_csv(out_dir / "gifts.csv", index=False, date_format="%Y-%m-%d")
    manifest = {
        "synthetic": True,
        "generator": "donorlab.synth",
        "config": {**asdict(cfg), "end_date": str(cfg.end_date.date())},
        "donors": len(donors),
        "gifts": len(gifts),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (out_dir / "SYNTHETIC_DATA.txt").write_text(SYNTHETIC_BANNER + "\n")


def write_npsp(donors: pd.DataFrame, gifts: pd.DataFrame, out_dir: Path, cfg: SynthConfig) -> None:
    """Write the same data shaped like a Salesforce NPSP export (Contacts + Opportunities).

    Also adds a few non-"Closed Won" opportunities (pledges, lost asks) that the loader must drop.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    contacts = pd.DataFrame(
        {
            "Id": donors["donor_id"],
            "Name": donors["name"],
            "MobilePhone": donors["phone"],
            "LeadSource": donors["channel"].map(NPSP_LEAD_SOURCE),
            "npe01__SYSTEM_AccountType__c": donors["donor_type"].map(
                {"individual": "Household Account", "organisation": "Organization"}
            ),
        }
    )
    contacts.to_csv(out_dir / "npsp_contacts.csv", index=False)

    opps = pd.DataFrame(
        {
            "Id": gifts["gift_id"],
            "npsp__Primary_Contact__c": gifts["donor_id"],
            "CloseDate": gifts["gift_date"].dt.strftime("%Y-%m-%d"),
            "Amount": gifts["amount"].map(lambda v: f"{v:.2f}"),
            "StageName": "Closed Won",
            "npe03__Recurring_Donation__c": gifts["recurring_id"],
            "npsp__Acknowledgment_Date__c": gifts["acknowledged_date"].dt.strftime("%Y-%m-%d"),
        }
    )
    rng = np.random.default_rng(cfg.seed + 1)
    noise_idx = rng.choice(len(opps), size=max(1, len(opps) // 40), replace=False)
    noise = opps.iloc[noise_idx].copy()
    noise["Id"] = [f"X{i + 1:06d}" for i in range(len(noise))]
    noise["StageName"] = rng.choice(["Pledged", "Closed Lost", "Prospecting"], size=len(noise))
    noise["npe03__Recurring_Donation__c"] = None
    noise["npsp__Acknowledgment_Date__c"] = None
    pd.concat([opps, noise], ignore_index=True).to_csv(
        out_dir / "npsp_opportunities.csv", index=False
    )
    (out_dir / "SYNTHETIC_DATA.txt").write_text(SYNTHETIC_BANNER + "\n")
    manifest = {
        "synthetic": True,
        "generator": "donorlab.synth",
        "shape": "salesforce-npsp",
        "config": {**asdict(cfg), "end_date": str(cfg.end_date.date())},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
