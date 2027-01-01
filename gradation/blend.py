"""Combined grading of two or more aggregates and its distance from the power line."""
import numpy as np
import pandas as pd

from .limits import check_grading
from .sieve import GradationError, passing_at


def common_table(gradings):
    """Percent passing of every aggregate on every sieve used by any of them.

    gradings is {name: Series of percent passing indexed by sieve in mm}. Nothing is
    interpolated: an aggregate with no known value on a sieve is an error.
    """
    sieves = sorted({float(s) for p in gradings.values() for s in p.index}, reverse=True)
    table = pd.DataFrame({name: [passing_at(p, s) for s in sieves] for name, p in gradings.items()}, index=sieves)
    for name in table.columns:
        gaps = table.index[table[name].isna()].tolist()
        if gaps:
            raise GradationError(f"Aggregate {name} has no result on the {', '.join(f'{s:g}' for s in gaps)} mm sieve(s). "
                                 "Every aggregate in a blend needs a result on every sieve used.")
    return table


def combine(table, proportions):
    """Combined percent passing. proportions is {name: percent by mass}, summing to 100."""
    if set(proportions) != set(table.columns):
        raise GradationError("Give one proportion for each aggregate in the blend.")
    if any(v < 0 for v in proportions.values()) or abs(sum(proportions.values()) - 100) > 0.01:
        raise GradationError("Blend proportions must not be negative and must add up to 100.")
    return sum(table[name] * pct / 100.0 for name, pct in proportions.items())


def power_line(sieves, max_size, exponent=0.45):
    """Maximum-density line: percent passing = 100 * (d / D) ** exponent, capped at 100."""
    if max_size <= 0:
        raise GradationError("The maximum size must be greater than zero.")
    return np.minimum(100.0, 100.0 * (np.asarray(sieves, dtype=float) / max_size) ** exponent)


def deviation(combined, max_size, exponent=0.45):
    """(table, rms) of combined minus power line, on the sieves no larger than max_size."""
    c = combined[combined.index <= max_size * (1 + 1e-9)]
    if c.empty:
        raise GradationError("No sieve is at or below the stated maximum size.")
    line = power_line(c.index, max_size, exponent)
    t = pd.DataFrame({"sieve_mm": c.index, "combined": c.to_numpy(), "power_line": line, "deviation": c.to_numpy() - line})
    return t, float(np.sqrt(np.mean(t["deviation"] ** 2)))


def best_two(table, max_size, exponent=0.45, band=None):
    """Search the proportion of the first of two aggregates from 0 to 100 in steps of 1.

    Without a band, the smallest root-mean-square deviation from the power line wins.
    With a band (a grading from the gradings file), the smallest total amount outside
    the band wins, and ties go to the smaller deviation from the power line.
    """
    if table.shape[1] != 2:
        raise GradationError("The proportion search works with exactly two aggregates.")
    a, b = table.columns
    best = None
    for pct in range(101):
        combined = combine(table, {a: pct, b: 100 - pct})
        rms = deviation(combined, max_size, exponent)[1]
        outside = 0.0
        if band is not None:
            outside = check_grading(combined, band)[0]["outside_by"].sum(skipna=False)
            if np.isnan(outside):
                raise GradationError(f"The blend has no result on a sieve of the band '{band['name']}'.")
        score = (round(float(outside), 9), rms)
        if best is None or score < best[0]:
            best = (score, {a: pct, b: 100 - pct})
    return {"proportions": best[1], "outside_band": best[0][0], "rms": best[0][1]}
