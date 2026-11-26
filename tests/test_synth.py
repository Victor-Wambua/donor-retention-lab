import pandas as pd

from donorlab.synth import SynthConfig, generate


def test_generator_is_deterministic_for_a_seed():
    cfg = SynthConfig(seed=5, n_donors=400)
    d1, g1 = generate(cfg)
    d2, g2 = generate(cfg)
    pd.testing.assert_frame_equal(d1, d2)
    pd.testing.assert_frame_equal(g1, g2)


def test_different_seeds_differ():
    _, g1 = generate(SynthConfig(seed=1, n_donors=400))
    _, g2 = generate(SynthConfig(seed=2, n_donors=400))
    assert len(g1) != len(g2) or not g1["amount"].equals(g2["amount"])


def test_invariants(synth_small):
    cfg, donors, gifts = synth_small
    assert len(donors) == cfg.n_donors
    assert donors["donor_id"].is_unique and gifts["gift_id"].is_unique
    assert set(gifts["donor_id"]) <= set(donors["donor_id"])
    assert set(gifts["donor_id"]) == set(donors["donor_id"]), "every donor has at least one gift"
    assert gifts["amount"].dtype.kind == "i", "money is integer shillings"
    assert (gifts["amount"] > 0).all()
    assert gifts["gift_date"].min() >= pd.Timestamp("2020-01-01")
    assert gifts["gift_date"].max() <= cfg.end_date
    ack = gifts["acknowledged_date"].dropna()
    assert (ack >= gifts.loc[ack.index, "gift_date"]).all()
    assert (ack <= cfg.end_date).all(), "an extract cannot contain future acknowledgements"
    rec = gifts[gifts["is_recurring"]]
    assert rec["recurring_id"].notna().all()
    assert gifts.loc[~gifts["is_recurring"], "recurring_id"].isna().all()


def test_data_is_labelled_fake(synth_small):
    _, donors, _ = synth_small
    assert donors["phone"].str.startswith("+254700").all()
    assert set(donors["channel"]) == {
        "online_campaign",
        "events",
        "referral",
        "school_drive",
        "institutional",
    }
    assert (donors[donors["channel"] == "institutional"]["donor_type"] == "organisation").all()


def test_seasonality_year_end_peak_for_one_off_gifts(synth_small):
    _, _, gifts = synth_small
    one_off = gifts[~gifts["is_recurring"]]
    by_month = one_off.groupby(one_off["gift_date"].dt.month).size()
    assert by_month.idxmax() == 12
    assert by_month[12] > 1.5 * by_month.drop(12).mean()


def test_monthly_donors_give_once_per_month(synth_small):
    _, _, gifts = synth_small
    rec = gifts[gifts["is_recurring"]]
    per_month = rec.groupby(["donor_id", rec["gift_date"].dt.to_period("M")]).size()
    assert per_month.max() == 1
