import pandas as pd
import pytest

from donorlab.synth import SynthConfig, generate


def make_gifts(rows):
    """rows: (donor_id, 'YYYY-MM-DD', amount[, recurring])."""
    recs = []
    for i, r in enumerate(rows):
        recs.append(
            {
                "gift_id": f"G{i:04d}",
                "donor_id": r[0],
                "gift_date": pd.Timestamp(r[1]),
                "amount": r[2],
                "is_recurring": bool(r[3]) if len(r) > 3 else False,
                "recurring_id": "RD-1" if len(r) > 3 and r[3] else None,
                "acknowledged_date": pd.NaT,
            }
        )
    return pd.DataFrame(recs)


@pytest.fixture(scope="session")
def synth_small():
    cfg = SynthConfig(seed=11, n_donors=1500)
    donors, gifts = generate(cfg)
    return cfg, donors, gifts
