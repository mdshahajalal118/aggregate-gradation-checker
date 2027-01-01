"""Grading limits: load the gradings file and compare percent passing with it."""
import numpy as np
import pandas as pd
import yaml

from .sieve import EPS, ROOT, GradationError, passing_at

GRADINGS_PATH = ROOT / "config" / "gradings.yaml"


def load_gradings(path=None):
    with open(path or GRADINGS_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_grading(gradings, name):
    if name not in gradings:
        raise GradationError(f"Unknown grading '{name}'. Available: {', '.join(sorted(gradings))}.")
    g = gradings[name]
    limits = {float(k): (float(v[0]), float(v[1])) for k, v in g["limits"].items()}
    if any(lo > hi for lo, hi in limits.values()):
        raise GradationError(f"Grading '{name}': a lower limit is above its upper limit.")
    return {"name": name, "description": g.get("description", ""), "limits": limits, "fineness_modulus": g.get("fineness_modulus")}


def judge(value, lower, upper):
    """(status, amount outside). A value exactly on a limit is inside."""
    if np.isnan(value):
        return "NOT TESTED", float("nan")
    if value < lower - EPS:
        return "LOW", lower - value
    if value > upper + EPS:
        return "HIGH", value - upper
    return "ok", 0.0


def check_grading(passing, grading, fm=None):
    """Compare percent passing with a grading.

    Returns (table, fm_result). The table has one row per sieve in the grading. A
    sieve the sample was not tested on is NOT TESTED and counts as not passing.
    fm_result is None when the grading has no fineness-modulus limits or fm is None.
    """
    rows = []
    for sieve in sorted(grading["limits"], reverse=True):
        lower, upper = grading["limits"][sieve]
        value = passing_at(passing, sieve)
        status, outside = judge(value, lower, upper)
        rows.append({"sieve_mm": sieve, "pct_passing": value, "lower": lower, "upper": upper, "status": status, "outside_by": outside})
    fm_result = None
    if grading["fineness_modulus"] and fm is not None:
        lower, upper = map(float, grading["fineness_modulus"])
        status, outside = judge(fm, lower, upper)
        fm_result = {"fm": fm, "lower": lower, "upper": upper, "status": status, "outside_by": outside}
    return pd.DataFrame(rows), fm_result


def passes(table, fm_result=None):
    return bool((table["status"] == "ok").all() and (fm_result is None or fm_result["status"] == "ok"))
