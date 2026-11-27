import json

import pytest

from donorlab.cli import main


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("cli")
    assert main(["generate", "--out", str(d / "data"), "--donors", "1500", "--seed", "9"]) == 0
    assert main(["analyze", "--data", str(d / "data"), "--out", str(d / "out"), "--top", "40"]) == 0
    assert (
        main(
            [
                "report",
                "--analysis",
                str(d / "out" / "analysis.json"),
                "--out",
                str(d / "out" / "report.html"),
            ]
        )
        == 0
    )
    return d


def test_pipeline_outputs(run_dir):
    out = run_dir / "out"
    for name in (
        "analysis.json",
        "contact_list.csv",
        "lapse_scores.csv",
        "lybunt_sybunt.csv",
        "report.html",
    ):
        assert (out / name).exists(), name
    analysis = json.loads((out / "analysis.json").read_text())
    assert analysis["meta"]["synthetic"] is True
    assert analysis["model"]["setup"]["leakage_guard"] == "passed"


def test_contact_list_shape(run_dir):
    import pandas as pd

    c = pd.read_csv(run_dir / "out" / "contact_list.csv")
    assert 0 < len(c) <= 40
    assert c["rank"].is_monotonic_increasing
    assert c["value_at_risk_kes"].is_monotonic_decreasing
    assert (c["risk_score"] >= 0.30).all()
    assert (c["data_source"] == "synthetic").all()
    assert c["top_reasons"].str.len().gt(0).all()
    assert (c["donor_type"] == "organisation").sum() <= 20


def test_report_is_self_contained_and_labelled_synthetic(run_dir):
    html = (run_dir / "out" / "report.html").read_text()
    assert "SYNTHETIC DATA" in html
    assert "<svg" in html and "prefers-color-scheme: dark" in html and "@media print" in html
    for forbidden in ("http://", "https://", "<script", '<link rel="stylesheet"'):
        assert forbidden not in html.replace("http://www.w3.org/2000/svg", ""), forbidden


def test_report_accessibility_basics(run_dir):
    import re

    html = (run_dir / "out" / "report.html").read_text()
    assert '<html lang="en">' in html and 'href="#main"' in html and '<main id="main">' in html
    assert len(re.findall(r"<h1[ >]", html)) == 1
    tables = re.findall(r"<table.*?</table>", html, flags=re.S)
    assert tables and all("<caption" in t and 'scope="col"' in t for t in tables)
    svgs = re.findall(r"<svg class=\"chart\".*?>", html)
    assert svgs and all("aria-labelledby=" in s and 'role="img"' in s for s in svgs)
    assert 'class="tag"' not in html and "<textarea" not in html


def test_generate_banner_on_stderr(tmp_path, capsys):
    main(["generate", "--out", str(tmp_path), "--donors", "200"])
    assert "SYNTHETIC DATA" in capsys.readouterr().err


def test_analyze_without_data_exits_with_clear_error(tmp_path, capsys):
    code = main(["analyze", "--data", str(tmp_path / "missing"), "--out", str(tmp_path / "o")])
    assert code == 2
    assert "donorlab generate" in capsys.readouterr().err


def test_npsp_format_end_to_end(tmp_path):
    main(["generate", "--out", str(tmp_path / "n"), "--donors", "1500", "--format", "npsp"])
    code = main(
        [
            "analyze",
            "--npsp-opportunities",
            str(tmp_path / "n" / "npsp_opportunities.csv"),
            "--npsp-contacts",
            str(tmp_path / "n" / "npsp_contacts.csv"),
            "--mapping",
            "config/npsp_mapping.yaml",
            "--as-of",
            "2025-12-31",
            "--synthetic",
            "--out",
            str(tmp_path / "o"),
        ]
    )
    assert code == 0
    assert (tmp_path / "o" / "contact_list.csv").exists()
