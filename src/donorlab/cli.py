"""Command line: ``donorlab generate | analyze | report``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from . import __version__
from .npsp import load_npsp
from .pipeline import run_analysis, write_outputs
from .report import write_report
from .schema import SYNTHETIC_BANNER, DataValidationError, validate_donors, validate_gifts
from .synth import SynthConfig, generate, write_internal, write_npsp


def _banner(synthetic: bool) -> None:
    if synthetic:
        print(f"*** {SYNTHETIC_BANNER}", file=sys.stderr)


def cmd_generate(args: argparse.Namespace) -> int:
    cfg = SynthConfig(seed=args.seed, n_donors=args.donors)
    donors, gifts = generate(cfg)
    out = Path(args.out)
    if args.format == "npsp":
        write_npsp(donors, gifts, out, cfg)
    else:
        write_internal(donors, gifts, out, cfg)
    _banner(True)
    print(
        f"wrote {len(donors):,} donors and {len(gifts):,} gifts to {out}/ ({args.format} format, seed {cfg.seed})"
    )
    return 0


def _load(args: argparse.Namespace) -> tuple[pd.DataFrame, pd.DataFrame, bool, str, str | None]:
    """Return donors, gifts, synthetic flag, source label, extract date from the manifest."""
    if args.npsp_opportunities:
        donors, gifts, report = load_npsp(
            Path(args.npsp_opportunities),
            Path(args.mapping),
            Path(args.npsp_contacts) if args.npsp_contacts else None,
        )
        for line in report.lines():
            print(f"  loader: {line}", file=sys.stderr)
        return donors, gifts, bool(args.synthetic), "NPSP export", args.as_of
    data = Path(args.data)
    for name in ("donors.csv", "gifts.csv"):
        if not (data / name).exists():
            raise DataValidationError(
                f"{data / name} not found. Run `donorlab generate --out {data}` first, "
                "or pass --npsp-opportunities."
            )
    gifts = validate_gifts(pd.read_csv(data / "gifts.csv"))
    donors = validate_donors(pd.read_csv(data / "donors.csv", keep_default_na=False), gifts)
    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    synthetic = bool(manifest.get("synthetic", False)) or bool(args.synthetic)
    as_of = args.as_of or manifest.get("config", {}).get("end_date")
    return donors, gifts, synthetic, "synthetic generator" if synthetic else "CSV files", as_of


def cmd_analyze(args: argparse.Namespace) -> int:
    donors, gifts, synthetic, source, as_of = _load(args)
    _banner(synthetic)
    analysis, tables = run_analysis(
        donors, gifts, synthetic=synthetic, source=source, as_of=as_of, top_n=args.top
    )
    written = write_outputs(analysis, tables, Path(args.out))
    m = analysis["model"]
    best = m["results"][m["chosen"]]
    k = analysis["kpis"]
    print(f"retention {k['year'] - 1}->{k['year']}: {k['retention']:.1%}")
    print(
        f"lapse model ({m['chosen']}): ROC-AUC {best['roc_auc']:.3f}, PR-AUC {best['pr_auc']:.3f}, "
        f"top-10% finds {best['top10']['capture']:.1%} of lapses"
    )
    for p in written:
        print(f"wrote {p}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    analysis_path = Path(args.analysis)
    if not analysis_path.exists():
        raise DataValidationError(f"{analysis_path} not found. Run `donorlab analyze` first.")
    include = True if args.include_contacts else (False if args.no_contacts else None)
    out = write_report(analysis_path, Path(args.out), include)
    meta = json.loads(analysis_path.read_text())["meta"]
    _banner(meta["synthetic"])
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB, self-contained)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="donorlab", description="Donor retention analytics for nonprofits."
    )
    p.add_argument("--version", action="version", version=f"donorlab {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="write a seeded SYNTHETIC donor history")
    g.add_argument("--out", default="data", help="output directory (default: data)")
    g.add_argument("--seed", type=int, default=42)
    g.add_argument("--donors", type=int, default=8000)
    g.add_argument("--format", choices=["internal", "npsp"], default="internal")
    g.set_defaults(func=cmd_generate)

    a = sub.add_parser("analyze", help="run every analysis and the lapse-risk model")
    a.add_argument("--data", default="data", help="directory with donors.csv and gifts.csv")
    a.add_argument("--npsp-opportunities", help="Salesforce NPSP Opportunity export (CSV)")
    a.add_argument("--npsp-contacts", help="Salesforce NPSP Contact export (CSV)")
    a.add_argument("--mapping", default="config/npsp_mapping.yaml")
    a.add_argument("--as-of", help="extract date YYYY-MM-DD (default: inferred)")
    a.add_argument("--synthetic", action="store_true", help="label the input as synthetic")
    a.add_argument("--top", type=int, default=100, help="rows in the contact list")
    a.add_argument("--out", default="out")
    a.set_defaults(func=cmd_analyze)

    r = sub.add_parser("report", help="write the self-contained HTML briefing")
    r.add_argument("--analysis", default="out/analysis.json")
    r.add_argument("--out", default="out/report.html")
    r.add_argument("--include-contacts", action="store_true", help="show donor names in the report")
    r.add_argument("--no-contacts", action="store_true", help="never show donor names")
    r.set_defaults(func=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except DataValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
