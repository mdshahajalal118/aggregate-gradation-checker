"""End-to-end tests of the command line on the example files. Run with:  python -m pytest -q"""
from pathlib import Path

import pandas as pd
import pytest

from gradation.cli import main

EX = Path(__file__).resolve().parent.parent / "examples"
SIEVE, SERIES = str(EX / "sieve_results.csv"), str(EX / "sand_series.csv")


def test_analyze(capsys, tmp_path):
    out = tmp_path / "a.csv"
    main(["analyze", SIEVE, "--out", str(out)])
    text = capsys.readouterr().out
    assert "Sample FA-1" in text and "Sample RCA-57" in text and "Mass check" in text
    saved = pd.read_csv(out)
    fa = saved[saved["sample_id"] == "FA-1"]
    assert fa["cum_pct_retained"].iloc[1] == pytest.approx(12 / 500.6 * 100, abs=1e-3)
    assert len(saved) == 7 + 11 + 11


def test_check_passes_and_fails(capsys):
    main(["check", SIEVE, "--grading", "c33-57", "--sample", "CA-57", "--sample", "RCA-57"])
    text = capsys.readouterr().out
    assert text.count("within the grading limits") == 1 and text.count("OUTSIDE the grading limits") == 1
    assert "HIGH" in text


def test_blend_with_search(capsys):
    main(["blend", SIEVE, "--mix", "FA-1=40", "CA-57=60", "--max-size", "25", "--optimise", "rms"])
    text = capsys.readouterr().out
    assert "Blend: FA-1 40%, CA-57 60%" in text and "Best blend:" in text


def test_consistency(capsys):
    main(["consistency", SERIES])
    assert "Samples flagged: 1 of 6" in capsys.readouterr().out


@pytest.mark.parametrize("argv, message", [
    (["check", SIEVE, "--grading", "no-such"], "Unknown grading"),
    (["check", SIEVE, "--grading", "c33-57", "--sample", "XX"], "Unknown sample"),
    (["blend", SIEVE, "--mix", "FA-1=40", "CA-57=50", "--max-size", "25"], "add up to 100"),
    (["analyze", "no_such_file.csv"], "Error"),
])
def test_errors_are_reported_clearly(argv, message):
    with pytest.raises(SystemExit, match=message):
        main(argv)
