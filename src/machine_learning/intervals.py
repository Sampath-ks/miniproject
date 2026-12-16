"""Prediction intervals from chronological calibration.

A forecast's range is learned from how far earlier forecasts were from what
actually happened: forecasts made for one season (by a model that had not seen
it) are grouped into bins by their predicted value, and each bin stores the
range that held the actual result ``level`` of the time. The next season's
forecasts take the range of the bin they fall in. Coverage is then checked on
that next season, which the calibration never saw.

Works for counts with many ties (wickets are mostly 0 or 1): the lower end is
the 10th percentile and the upper end is raised until the bin's coverage
reaches ``level``, so "80%" means "at least 80%" on the calibration season.
"""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np

LEVEL = 0.8
BINS = 10


def fit(pred, actual, level: float = LEVEL, bins: int = BINS) -> Dict[str, list]:
    pred = np.asarray(pred, dtype=float)
    actual = np.asarray(actual, dtype=float)
    ok = ~(np.isnan(pred) | np.isnan(actual))
    pred, actual = pred[ok], actual[ok]
    edges = np.unique(np.quantile(pred, np.linspace(0, 1, bins + 1)[1:-1]))
    idx = np.searchsorted(edges, pred, side="right")
    lo, hi = [], []
    q_lo = (1 - level) / 2
    for b in range(len(edges) + 1):
        y = actual[idx == b]
        if len(y) == 0:          # empty bin (only possible with tied edges): use all data
            y = actual
        low = float(np.quantile(y, q_lo, method="lower"))
        below = float(np.mean(y < low))
        high = float(np.quantile(y, min(1.0, level + below), method="higher"))
        lo.append(low)
        hi.append(high)
    return {"edges": edges.tolist(), "lo": lo, "hi": hi, "level": level}


def apply(spec: Dict[str, list], pred) -> Tuple[np.ndarray, np.ndarray]:
    pred = np.atleast_1d(np.asarray(pred, dtype=float))
    idx = np.searchsorted(np.asarray(spec["edges"]), pred, side="right")
    return np.asarray(spec["lo"])[idx], np.asarray(spec["hi"])[idx]


def score(spec: Dict[str, list], pred, actual) -> Dict[str, float]:
    """Coverage and mean width of ``spec`` on new data."""
    actual = np.asarray(actual, dtype=float)
    lo, hi = apply(spec, pred)
    ok = ~np.isnan(actual)
    inside = (actual[ok] >= lo[ok]) & (actual[ok] <= hi[ok])
    return {"n": int(ok.sum()), "coverage": float(inside.mean()) if ok.any() else float("nan"),
            "mean_width": float((hi[ok] - lo[ok]).mean()) if ok.any() else float("nan")}
