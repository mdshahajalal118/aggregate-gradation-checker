"""Tests for the sieve arithmetic, limit checks, blends and consistency. Run with:  python -m pytest -q"""
import numpy as np
import pandas as pd
import pytest

from gradation.blend import best_two, combine, common_table, deviation, power_line
from gradation.consistency import consistency
from gradation.limits import check_grading, get_grading, load_gradings, passes
from gradation.sieve import GradationError, analyze, fineness_modulus, load_samples, passing_at

SETTINGS = {"mass_tolerance_percent": 0.3, "nominal_max_min_passing": 90}
SIEVES = ["9.5", "4.75", "2.36", "1.18", "0.6", "0.3", "0.15", "pan"]
MASSES = [0, 10, 70, 100, 120, 110, 70, 20]          # total 500 g


def write(tmp_path, rows, header="sample_id,sieve_mm,mass_retained_g"):
    path = tmp_path / "s.csv"
    path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def sand(tmp_path, sieves=SIEVES, masses=MASSES, original=None):
    head = "sample_id,sieve_mm,mass_retained_g" + (",original_mass_g" if original else "")
    rows = [f"A,{s},{m}" + (f",{original}" if original else "") for s, m in zip(sieves, masses)]
    return load_samples(write(tmp_path, rows, head))["A"]


def series(values, sieves):
    return pd.Series(values, index=sieves, dtype=float)


def test_hand_calculated_sieve_analysis(tmp_path):
    r = analyze(sand(tmp_path), SETTINGS)
    assert r["table"]["pct_retained"].tolist() == pytest.approx([0, 2, 14, 20, 24, 22, 14])
    assert r["table"]["cum_pct_retained"].tolist() == pytest.approx([0, 2, 16, 36, 60, 82, 96])
    assert r["table"]["pct_passing"].tolist() == pytest.approx([100, 98, 84, 64, 40, 18, 4])
    assert r["fm"] == pytest.approx(2.92)             # (0+2+16+36+60+82+96) / 100
    assert r["fm_missing"] == []                      # sieves above 9.5 mm retain nothing
    assert r["max_size"] == 9.5 and r["nominal_max_size"] == 4.75
    assert r["mass_check"] is None


def test_mass_check_against_original_mass(tmp_path):
    assert analyze(sand(tmp_path, original=501), SETTINGS)["mass_check"]["ok"]           # 0.20 %
    bad = analyze(sand(tmp_path, original=502), SETTINGS)
    assert bad["mass_check"]["difference_pct"] == pytest.approx(2 / 502 * 100)           # 0.40 %
    assert not bad["mass_check"]["ok"]
    assert bad["table"]["pct_retained"].iloc[1] == pytest.approx(10 / 502 * 100)         # basis is the original mass


def test_percent_passing_input_and_missing_fm_sieves(tmp_path):
    rows = [f"B,{s},{p}" for s, p in zip([9.5, 4.75, 2.36, 0.6, 0.3, 0.15], [100, 98, 84, 40, 18, 4])]
    r = analyze(load_samples(write(tmp_path, rows, "sample_id,sieve_mm,percent_passing"))["B"], SETTINGS)
    assert r["fm_missing"] == [1.18]                  # not interpolated, reported as missing
    assert r["fm"] == pytest.approx(2.56)             # 2.92 less the 0.36 of the missing sieve
    assert r["table"]["pct_retained"].tolist() == pytest.approx([0, 2, 14, 44, 22, 14])


def test_passing_at_extends_only_where_the_value_is_certain():
    p = series([100, 60, 0], [19, 9.5, 4.75])
    assert passing_at(p, 37.5) == 100 and passing_at(p, 2.36) == 0 and np.isnan(passing_at(p, 12.5))
    q = series([95, 5], [19, 9.5])
    assert np.isnan(passing_at(q, 37.5)) and np.isnan(passing_at(q, 4.75))
    assert fineness_modulus(p)[0] == pytest.approx(6.4)   # 40 on 9.5 mm, 100 on each of the six finer sieves


@pytest.mark.parametrize("sieves, masses, message", [
    (["4.75", "9.5", "2.36", "pan"], [1, 2, 3, 4], "out of order"),
    (["9.5", "pan", "4.75"], [1, 2, 3], "out of order"),
    (["9.5", "4.75", "pan"], [1, -2, 3], "negative"),
    (["9.5", "4.75", "2.36"], [1, 2, 3], "missing pan"),
])
def test_bad_input_is_rejected(tmp_path, sieves, masses, message):
    with pytest.raises(GradationError, match=message):
        sand(tmp_path, sieves, masses)


def test_limits_at_the_boundaries():
    g = get_grading(load_gradings(), "c33-fine")
    on_limits = series([100, 95, 80, 85, 25, 30, 10], [9.5, 4.75, 2.36, 1.18, 0.6, 0.3, 0.15])
    table, fm = check_grading(on_limits, g, fm=3.1)
    assert passes(table, fm) and (table["outside_by"] == 0).all()
    off = on_limits.copy()
    off[4.75], off[0.15] = 94.9, 10.5
    table, fm = check_grading(off, g, fm=3.15)
    assert table["status"].tolist() == ["ok", "LOW", "ok", "ok", "ok", "ok", "HIGH"]
    assert table["outside_by"].tolist() == pytest.approx([0, 0.1, 0, 0, 0, 0, 0.5])
    assert fm["status"] == "HIGH" and fm["outside_by"] == pytest.approx(0.05) and not passes(table, fm)


def test_untested_sieve_and_unknown_grading():
    gradings = load_gradings()
    table, _ = check_grading(series([100, 96, 8, 2], [37.5, 25, 4.75, 2.36]), get_grading(gradings, "c33-57"))
    assert table.loc[table["sieve_mm"] == 12.5, "status"].item() == "NOT TESTED" and not passes(table)
    with pytest.raises(GradationError, match="Unknown grading 'c33-99'"):
        get_grading(gradings, "c33-99")


def test_shipped_gradings_match_the_stated_starting_values():
    g = load_gradings()
    assert get_grading(g, "c33-fine")["limits"] == {9.5: (100, 100), 4.75: (95, 100), 2.36: (80, 100), 1.18: (50, 85),
                                                    0.6: (25, 60), 0.3: (5, 30), 0.15: (0, 10)}
    assert g["c33-fine"]["fineness_modulus"] == [2.3, 3.1]
    assert get_grading(g, "c33-57")["limits"] == {37.5: (100, 100), 25: (95, 100), 12.5: (25, 60), 4.75: (0, 10), 2.36: (0, 5)}
    assert get_grading(g, "c33-67")["limits"] == {25: (100, 100), 19: (90, 100), 9.5: (20, 55), 4.75: (0, 10), 2.36: (0, 5)}


def test_power_line():
    assert power_line([19, 9.5, 4.75, 38], 19).tolist() == pytest.approx([100, 100 * 0.5 ** 0.45, 100 * 0.25 ** 0.45, 100])
    assert 100 * 0.5 ** 0.45 == pytest.approx(73.204, abs=1e-3)


def test_blend_arithmetic_and_deviation():
    table = common_table({"A": series([100, 80, 40], [19, 9.5, 4.75]), "B": series([100, 90], [9.5, 4.75])})
    assert table["B"].tolist() == [100, 100, 90]      # B passes everything at 9.5 mm, so also at 19 mm
    combined = combine(table, {"A": 50, "B": 50})
    assert combined.tolist() == pytest.approx([100, 90, 65])
    dev, rms = deviation(combined, 19)
    d1, d2 = 90 - 100 * 0.5 ** 0.45, 65 - 100 * 0.25 ** 0.45
    assert dev["deviation"].tolist() == pytest.approx([0, d1, d2])
    assert rms == pytest.approx(np.sqrt((d1 ** 2 + d2 ** 2) / 3))
    assert fineness_modulus(combined)[1] == [0.15, 0.3, 0.6, 1.18, 2.36]
    with pytest.raises(GradationError, match="add up to 100"):
        combine(table, {"A": 50, "B": 40})
    with pytest.raises(GradationError, match="no result on the 9.5 mm"):
        common_table({"A": series([100, 80, 40], [19, 9.5, 4.75]), "C": series([100, 50], [19, 4.75])})


def test_proportion_search():
    sieves = [19, 9.5, 4.75, 2.36]
    line = power_line(sieves, 19)
    offset = np.array([0, 10, 10, 10])
    table = common_table({"A": series(line + offset, sieves), "B": series(line - 3 * offset, sieves)})
    best = best_two(table, 19)
    assert best["proportions"] == {"A": 75, "B": 25} and best["rms"] == pytest.approx(0, abs=1e-9)
    band = {"name": "band", "limits": {9.5: (60.0, 65.0)}, "fineness_modulus": None}
    best = best_two(table, 19, band=band)             # combined at 9.5 mm = 43.2 + 0.4 * (percent of A)
    assert best["outside_band"] == 0 and best["proportions"]["A"] == 54   # 42 to 54 fit; 54 is nearest the line


def test_consistency_flag():
    t = consistency(list("abcde"), [2.80, 2.70, 2.75, 2.96, 2.50], tolerance=0.20)
    assert np.isnan(t["base_fm"].iloc[0]) and t["flag"].iloc[0] == ""
    assert t["base_fm"].tolist()[1:] == pytest.approx([2.80, 2.75, 2.75, 2.8025])
    assert t["flag"].tolist()[1:] == ["ok", "ok", "FLAG", "FLAG"]          # +0.21 and -0.3025
    fixed = consistency(list("ab"), [2.90, 2.91], tolerance=0.20, base=2.70)
    assert fixed["flag"].tolist() == ["ok", "FLAG"]                        # exactly 0.20 is not flagged
    assert consistency(list("abc"), [2.0, 3.0, 2.5], window=1)["base_fm"].tolist()[1:] == [2.0, 3.0]
