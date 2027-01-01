"""Fineness-modulus consistency of a series of samples of the same aggregate."""
import numpy as np
import pandas as pd

from .sieve import EPS


def consistency(sample_ids, fms, tolerance=0.20, base=None, window=10):
    """Flag samples whose fineness modulus is more than `tolerance` from the base value.

    If `base` is given it is used for every sample. Otherwise the base is the mean of
    up to `window` preceding samples, so the first sample has no base and is not
    judged. Flagged samples stay in the running mean.
    """
    rows = []
    for i, (sid, fm) in enumerate(zip(sample_ids, fms)):
        b = base if base is not None else (float(np.mean(fms[max(0, i - window):i])) if i else float("nan"))
        diff = fm - b
        flag = "" if np.isnan(diff) else ("FLAG" if abs(diff) > tolerance + EPS else "ok")
        rows.append({"sample_id": sid, "fm": fm, "base_fm": b, "difference": diff, "flag": flag})
    return pd.DataFrame(rows)
