from pathlib import Path

import pandas as pd
import pytest

from donorlab.npsp import load_npsp
from donorlab.schema import DataValidationError
from donorlab.synth import SynthConfig, generate, write_npsp

MAPPING = Path(__file__).resolve().parent.parent / "config" / "npsp_mapping.yaml"


@pytest.fixture(scope="module")
def npsp_dir(tmp_path_factory):
    cfg = SynthConfig(seed=3, n_donors=300)
    donors, gifts = generate(cfg)
    out = tmp_path_factory.mktemp("npsp")
    write_npsp(donors, gifts, out, cfg)
    return out, donors, gifts


def test_round_trip_matches_internal_data(npsp_dir):
    out, donors, gifts = npsp_dir
    d2, g2, report = load_npsp(out / "npsp_opportunities.csv", MAPPING, out / "npsp_contacts.csv")
    assert len(g2) == len(gifts)
    assert (
        sum(report.dropped_not_won.values()) == 300 * 0 + sum(report.dropped_not_won.values()) > 0
    )
    pd.testing.assert_series_equal(
        g2["amount"], gifts.sort_values(["gift_date", "gift_id"]).reset_index(drop=True)["amount"]
    )
    assert set(d2["channel"]) == set(donors["channel"])
    assert (
        d2.set_index("donor_id")["donor_type"] == donors.set_index("donor_id")["donor_type"]
    ).all()
    assert g2["is_recurring"].sum() == gifts["is_recurring"].sum()


def _write(tmp_path, opps: pd.DataFrame, contacts: pd.DataFrame | None = None):
    opps.to_csv(tmp_path / "o.csv", index=False)
    if contacts is not None:
        contacts.to_csv(tmp_path / "c.csv", index=False)
        return tmp_path / "o.csv", tmp_path / "c.csv"
    return tmp_path / "o.csv", None


GOOD = {
    "Id": ["1", "2"],
    "npsp__Primary_Contact__c": ["C1", "C2"],
    "CloseDate": ["2024-01-05", "2024-02-05"],
    "Amount": ["500.00", "1,000"],
    "StageName": ["Closed Won", "Closed Won"],
}


def test_minimal_export_loads_without_contacts(tmp_path):
    o, _ = _write(tmp_path, pd.DataFrame(GOOD))
    donors, gifts, _ = load_npsp(o, MAPPING)
    assert list(gifts["amount"]) == [500, 1000]
    assert not gifts["is_recurring"].any()
    assert len(donors) == 2


def test_missing_required_column_is_a_clear_error(tmp_path):
    o, _ = _write(tmp_path, pd.DataFrame(GOOD).rename(columns={"CloseDate": "Close_Date"}))
    with pytest.raises(DataValidationError, match="gift_date -> 'CloseDate'"):
        load_npsp(o, MAPPING)


def test_bad_date_is_a_clear_error(tmp_path):
    bad = pd.DataFrame(GOOD)
    bad.loc[1, "CloseDate"] = "05/02/2024"
    o, _ = _write(tmp_path, bad)
    with pytest.raises(DataValidationError, match="not ISO dates"):
        load_npsp(o, MAPPING)


def test_bad_and_negative_amounts_are_rejected(tmp_path):
    bad = pd.DataFrame(GOOD)
    bad.loc[0, "Amount"] = "five hundred"
    o, _ = _write(tmp_path, bad)
    with pytest.raises(DataValidationError, match="non-numeric"):
        load_npsp(o, MAPPING)
    neg = pd.DataFrame(GOOD)
    neg.loc[0, "Amount"] = "-5"
    o, _ = _write(tmp_path, neg)
    with pytest.raises(DataValidationError, match="amount <= 0"):
        load_npsp(o, MAPPING)


def test_gift_without_contact_is_rejected(tmp_path):
    bad = pd.DataFrame(GOOD)
    bad.loc[0, "npsp__Primary_Contact__c"] = None
    o, _ = _write(tmp_path, bad)
    with pytest.raises(DataValidationError, match="no 'npsp__Primary_Contact__c'"):
        load_npsp(o, MAPPING)


def test_contact_missing_from_contacts_file_is_rejected(tmp_path):
    contacts = pd.DataFrame(
        {"Id": ["C1"], "Name": ["A"], "MobilePhone": [""], "LeadSource": ["Web"]}
    )
    o, c = _write(tmp_path, pd.DataFrame(GOOD), contacts)
    with pytest.raises(DataValidationError, match="not in the contacts file"):
        load_npsp(o, MAPPING, c)


def test_unmapped_lead_source_is_reported_not_silent(tmp_path):
    contacts = pd.DataFrame(
        {
            "Id": ["C1", "C2"],
            "Name": ["A", "B"],
            "MobilePhone": ["", ""],
            "LeadSource": ["Web", "Radio"],
        }
    )
    o, c = _write(tmp_path, pd.DataFrame(GOOD), contacts)
    donors, _, report = load_npsp(o, MAPPING, c)
    assert report.unmapped_channels == {"Radio": 1}
    assert donors.set_index("donor_id").loc["C2", "channel"] == "other"


def test_non_won_stages_are_dropped_and_counted(tmp_path):
    rows = pd.DataFrame(GOOD)
    rows.loc[1, "StageName"] = "Pledged"
    o, _ = _write(tmp_path, rows)
    _, gifts, report = load_npsp(o, MAPPING)
    assert len(gifts) == 1 and report.dropped_not_won == {"Pledged": 1}


def test_missing_files_and_bad_mapping(tmp_path):
    with pytest.raises(DataValidationError, match="not found"):
        load_npsp(tmp_path / "nope.csv", MAPPING)
    bad = tmp_path / "m.yaml"
    bad.write_text("opportunities:\n  donor_id: X\n")
    o, _ = _write(tmp_path, pd.DataFrame(GOOD))
    with pytest.raises(DataValidationError, match="needs"):
        load_npsp(o, bad)
