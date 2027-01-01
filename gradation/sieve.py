"""Sieve-analysis arithmetic: reading results, percent passing, fineness modulus, sizes."""
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.yaml"
# Sieves counted in the fineness modulus, mm: 150 um, then each sieve twice the one before.
FM_SERIES = (0.15, 0.3, 0.6, 1.18, 2.36, 4.75, 9.5, 19.0, 37.5, 75.0, 150.0)
EPS = 1e-9


class GradationError(ValueError):
    """A problem with the input that the user can fix."""


def load_settings(path=None):
    with open(path or SETTINGS_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_samples(path):
    """Read a sieve CSV. Returns {sample_id: sample} in file order.

    A sample is a dict with 'table' (sieve_mm plus mass_retained_g or percent_passing,
    largest sieve first), 'pan_g', 'original_mass_g' and 'date' (None when not given).
    """
    df = pd.read_csv(path, comment="#", skipinitialspace=True)
    df.columns = [str(c).strip().lower() for c in df.columns]
    for col in ("sample_id", "sieve_mm"):
        if col not in df.columns:
            raise GradationError(f"{path}: the file needs a '{col}' column.")
    has_mass, has_passing = "mass_retained_g" in df.columns, "percent_passing" in df.columns
    if has_mass == has_passing:
        raise GradationError(f"{path}: give either a 'mass_retained_g' or a 'percent_passing' column (one of them, not both).")
    col = "mass_retained_g" if has_mass else "percent_passing"
    return {str(sid): _clean(str(sid), g, col) for sid, g in df.groupby("sample_id", sort=False)}


def _clean(sid, g, col):
    label = g["sieve_mm"].astype(str).str.strip().str.lower()
    is_pan = label.isin(["pan", "0", "0.0"]).to_numpy()
    size = pd.to_numeric(label, errors="coerce").to_numpy(float)
    value = pd.to_numeric(g[col], errors="coerce").to_numpy(float)
    sieves = size[~is_pan]
    if np.isnan(sieves).any() or (sieves <= 0).any():
        raise GradationError(f"Sample {sid}: every sieve must be an opening in mm, or 'pan'.")
    if np.isnan(value).any():
        raise GradationError(f"Sample {sid}: a value in '{col}' is missing or not a number.")
    if (value < 0).any():
        raise GradationError(f"Sample {sid}: negative value in '{col}'.")
    if is_pan[:-1].any() or (np.diff(sieves) >= 0).any():
        raise GradationError(f"Sample {sid}: sieves are out of order. List them from the largest opening to the smallest, with the pan last.")
    sample = {"table": pd.DataFrame({"sieve_mm": sieves, col: value[~is_pan]}), "pan_g": None, "original_mass_g": None, "date": None}
    if col == "mass_retained_g":
        if not is_pan[-1]:
            raise GradationError(f"Sample {sid}: missing pan. Add a last row with sieve_mm 'pan' and the mass in the pan (0 if empty).")
        sample["pan_g"] = float(value[-1])
        if "original_mass_g" in g.columns and g["original_mass_g"].notna().any():
            sample["original_mass_g"] = float(g["original_mass_g"].dropna().iloc[0])
    else:
        passing = value[~is_pan]
        if (passing > 100 + EPS).any() or (np.diff(passing) > EPS).any():
            raise GradationError(f"Sample {sid}: percent passing must be between 0 and 100 and must not increase on a finer sieve.")
    if "date" in g.columns and g["date"].notna().any():
        sample["date"] = str(g["date"].dropna().iloc[0])
    return sample


def passing_at(passing, sieve):
    """Percent passing on a sieve, with no interpolation.

    A sieve that was not used has a known value in two cases only: it is larger than
    a sieve that everything passed (100), or smaller than a sieve that nothing passed
    (0). Otherwise the result is NaN.
    """
    sizes, values = passing.index.to_numpy(float), passing.to_numpy(float)
    hit = np.isclose(sizes, sieve, rtol=1e-6)
    if hit.any():
        return float(values[hit][0])
    if sieve > sizes.max() and values[sizes.argmax()] >= 100 - EPS:
        return 100.0
    if sieve < sizes.min() and values[sizes.argmin()] <= EPS:
        return 0.0
    return float("nan")


def fineness_modulus(passing):
    """Sum of cumulative percent retained on the standard series, divided by 100.

    Returns (value, missing). 'missing' lists the standard sieves that have no known
    value; they are left out of the sum, so the value is then only a partial sum.
    """
    total, missing = 0.0, []
    for sieve in FM_SERIES:
        p = passing_at(passing, sieve)
        if np.isnan(p):
            missing.append(sieve)
        else:
            total += 100.0 - p
    return total / 100.0, missing


def smallest_sieve_passing(passing, min_percent):
    """Smallest sieve used with at least min_percent passing, or None."""
    ok = passing[passing >= min_percent - EPS]
    return float(ok.index.min()) if len(ok) else None


def analyze(sample, settings):
    """Full calculation for one sample. Returns a dict; 'passing' is a Series indexed by sieve in mm."""
    t = sample["table"].copy()
    mass_check = None
    if "mass_retained_g" in t.columns:
        total = float(t["mass_retained_g"].sum() + sample["pan_g"])
        original = sample["original_mass_g"]
        basis = original if original else total
        if basis <= 0:
            raise GradationError("The total mass is zero.")
        t["pct_retained"] = t["mass_retained_g"] / basis * 100
        t["cum_pct_retained"] = t["pct_retained"].cumsum()
        t["pct_passing"] = 100 - t["cum_pct_retained"]
        if original:
            diff = abs(total - original) / original * 100
            tol = settings["mass_tolerance_percent"]
            mass_check = {"sum_g": total, "original_g": original, "difference_pct": diff, "tolerance_pct": tol, "ok": bool(diff <= tol + EPS)}
    else:
        t = t.rename(columns={"percent_passing": "pct_passing"})
        t["cum_pct_retained"] = 100 - t["pct_passing"]
        t["pct_retained"] = t["cum_pct_retained"].diff().fillna(t["cum_pct_retained"])
        t = t[["sieve_mm", "pct_retained", "cum_pct_retained", "pct_passing"]]
    passing = pd.Series(t["pct_passing"].to_numpy(), index=t["sieve_mm"].to_numpy())
    fm, missing = fineness_modulus(passing)
    return {"table": t, "passing": passing, "pan_g": sample["pan_g"], "date": sample["date"],
            "fm": fm, "fm_missing": missing, "mass_check": mass_check,
            "max_size": smallest_sieve_passing(passing, 100),
            "nominal_max_size": smallest_sieve_passing(passing, settings["nominal_max_min_passing"])}
