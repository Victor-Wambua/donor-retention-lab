"""Load a Salesforce NPSP Opportunity/Contact export into the internal schema.

Tested only on synthetic data shaped like an NPSP export (see ``synth.write_npsp``). The column
names come from ``config/npsp_mapping.yaml`` so an org with different field names edits the
YAML, not the code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import yaml

from .schema import DataValidationError, validate_donors, validate_gifts

REQUIRED_OPP_KEYS = ["donor_id", "gift_date", "amount", "stage"]


@dataclass
class LoadReport:
    """What the loader did, so nothing is dropped silently."""

    rows_read: int = 0
    gifts_kept: int = 0
    dropped_not_won: dict[str, int] = field(default_factory=dict)
    unmapped_channels: dict[str, int] = field(default_factory=dict)
    unmapped_donor_types: dict[str, int] = field(default_factory=dict)

    def lines(self) -> list[str]:
        out = [f"read {self.rows_read} opportunity rows, kept {self.gifts_kept} won gifts"]
        if self.dropped_not_won:
            parts = ", ".join(f"{k}={v}" for k, v in sorted(self.dropped_not_won.items()))
            out.append(f"dropped rows that are not won gifts: {parts}")
        if self.unmapped_channels:
            parts = ", ".join(f"{k!r}={v}" for k, v in sorted(self.unmapped_channels.items()))
            out.append(f"LeadSource values not in channel_map (mapped to 'other'): {parts}")
        if self.unmapped_donor_types:
            parts = ", ".join(f"{k!r}={v}" for k, v in sorted(self.unmapped_donor_types.items()))
            out.append(f"donor types not in donor_type_map (mapped to 'individual'): {parts}")
        return out


def load_mapping(path: Path) -> dict:
    path = Path(path)
    if not path.exists():
        raise DataValidationError(f"mapping file not found: {path}")
    try:
        mapping = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as exc:
        raise DataValidationError(f"mapping file {path} is not valid YAML: {exc}") from exc
    opps = mapping.get("opportunities")
    if not isinstance(opps, dict):
        raise DataValidationError(f"mapping file {path}: missing 'opportunities' section")
    missing = [k for k in REQUIRED_OPP_KEYS if not opps.get(k)]
    if missing:
        raise DataValidationError(
            f"mapping file {path}: opportunities section needs {missing} "
            f"(required: {REQUIRED_OPP_KEYS})"
        )
    mapping.setdefault("won_stages", ["Closed Won"])
    mapping.setdefault("channel_map", {})
    mapping.setdefault("donor_type_map", {})
    return mapping


def _read_csv(path: Path, label: str) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise DataValidationError(f"{label} file not found: {path}")
    try:
        return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DataValidationError(f"{label} file {path} could not be read as CSV: {exc}") from exc


def _check_columns(df: pd.DataFrame, section: dict, label: str, required: list[str]) -> None:
    problems = []
    for internal, column in section.items():
        if column and column not in df.columns:
            kind = "required" if internal in required else "optional"
            problems.append(f"{internal} -> {column!r} ({kind})")
    required_missing = [p for p in problems if "(required)" in p]
    if required_missing:
        raise DataValidationError(
            f"{label}: column(s) named in the mapping are not in the file: "
            + "; ".join(required_missing)
            + f". Columns present: {sorted(df.columns)[:12]}..."
        )
    for internal in list(section):
        if section[internal] and section[internal] not in df.columns:
            section[internal] = None  # optional column absent: carry on without it


def load_npsp(
    opportunities_csv: Path,
    mapping_yaml: Path,
    contacts_csv: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, LoadReport]:
    """Return ``(donors, gifts, report)`` in the internal schema, or raise DataValidationError."""
    mapping = load_mapping(mapping_yaml)
    omap = dict(mapping["opportunities"])
    raw = _read_csv(opportunities_csv, "opportunities")
    _check_columns(raw, omap, "opportunities", REQUIRED_OPP_KEYS)
    report = LoadReport(rows_read=len(raw))

    won = set(mapping["won_stages"])
    stage = raw[omap["stage"]].fillna("")
    keep = stage.isin(won)
    for name, count in stage[~keep].value_counts().items():
        report.dropped_not_won[str(name) or "(blank)"] = int(count)
    raw = raw[keep].copy()

    blank = raw[omap["donor_id"]].isna()
    if blank.any():
        raise DataValidationError(
            f"opportunities: {int(blank.sum())} won gift(s) have no {omap['donor_id']!r} "
            "(no contact). Fix or remove them in Salesforce, or map a different donor column."
        )

    gifts = pd.DataFrame(
        {
            "gift_id": raw[omap["gift_id"]]
            if omap.get("gift_id")
            else [f"G{i + 1:07d}" for i in range(len(raw))],
            "donor_id": raw[omap["donor_id"]],
            "gift_date": _parse_dates(raw[omap["gift_date"]], omap["gift_date"]),
            "amount": pd.to_numeric(
                raw[omap["amount"]].str.replace(",", "", regex=False), errors="coerce"
            ),
            "recurring_id": raw[omap["recurring_id"]] if omap.get("recurring_id") else pd.NA,
            "acknowledged_date": (
                _parse_dates(
                    raw[omap["acknowledged_date"]], omap["acknowledged_date"], allow_blank=True
                )
                if omap.get("acknowledged_date")
                else pd.NaT
            ),
        }
    )
    gifts["is_recurring"] = gifts["recurring_id"].notna()
    bad_amount = gifts["amount"].isna()
    if bad_amount.any():
        ex = raw.loc[bad_amount, omap["amount"]].iloc[0]
        raise DataValidationError(
            f"opportunities: {int(bad_amount.sum())} won gift(s) have a non-numeric "
            f"{omap['amount']!r} (first bad value: {ex!r})"
        )
    gifts = validate_gifts(gifts)
    report.gifts_kept = len(gifts)

    donors = _build_donors(gifts, raw, omap, mapping, contacts_csv, report)
    donors = validate_donors(donors, gifts)
    return donors, gifts, report


def _parse_dates(series: pd.Series, column: str, allow_blank: bool = False) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce", format="ISO8601")
    bad = parsed.isna() & series.notna()
    if not allow_blank:
        bad = bad | series.isna()
    if bad.any():
        example = series[bad].iloc[0] if series[bad].notna().any() else "(blank)"
        raise DataValidationError(
            f"opportunities: {int(bad.sum())} value(s) in {column!r} are not ISO dates "
            f"(YYYY-MM-DD). First bad value: {example!r}"
        )
    return parsed


def _build_donors(
    gifts: pd.DataFrame,
    raw: pd.DataFrame,
    omap: dict,
    mapping: dict,
    contacts_csv: Path | None,
    report: LoadReport,
) -> pd.DataFrame:
    ids = pd.DataFrame({"donor_id": sorted(gifts["donor_id"].unique())})
    if contacts_csv is None:
        donors = ids.copy()
        if omap.get("channel"):
            per_gift = pd.DataFrame(
                {
                    "donor_id": raw[omap["donor_id"]].to_numpy(),
                    "src": raw[omap["channel"]].to_numpy(),
                }
            )
            first_src = per_gift.dropna().drop_duplicates("donor_id").set_index("donor_id")["src"]
            donors["channel"] = donors["donor_id"].map(first_src)
            donors["channel"] = _map_channels(donors["channel"], mapping["channel_map"], report)
        return donors

    cmap = dict(mapping.get("contacts") or {})
    if not cmap.get("donor_id"):
        raise DataValidationError(
            "mapping file: 'contacts.donor_id' is required when a contacts file is used"
        )
    contacts = _read_csv(contacts_csv, "contacts")
    _check_columns(contacts, cmap, "contacts", ["donor_id"])
    out = pd.DataFrame({"donor_id": contacts[cmap["donor_id"]]})
    if cmap.get("name"):
        out["name"] = contacts[cmap["name"]]
    if cmap.get("phone"):
        out["phone"] = contacts[cmap["phone"]]
    if cmap.get("channel"):
        out["channel"] = _map_channels(contacts[cmap["channel"]], mapping["channel_map"], report)
    if cmap.get("donor_type"):
        dt = contacts[cmap["donor_type"]]
        tmap = mapping["donor_type_map"]
        unknown = dt.dropna()[~dt.dropna().isin(tmap)]
        for k, v in unknown.value_counts().items():
            report.unmapped_donor_types[str(k)] = int(v)
        out["donor_type"] = dt.map(tmap).fillna("individual")
    missing = set(gifts["donor_id"]) - set(out["donor_id"])
    if missing:
        raise DataValidationError(
            f"{len(missing)} donor(s) in opportunities are not in the contacts file, "
            f"e.g. {sorted(missing)[0]!r}. Export contacts for every donor who gave."
        )
    return out[out["donor_id"].isin(set(gifts["donor_id"]))]


def _map_channels(series: pd.Series, cmap: dict, report: LoadReport) -> pd.Series:
    present = series.dropna()
    for k, v in present[~present.isin(cmap)].value_counts().items():
        report.unmapped_channels[str(k)] = int(v)
    return series.map(cmap).fillna("other")
