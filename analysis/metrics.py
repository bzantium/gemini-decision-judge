"""Scoring rules and helpers for the judge records. Pure numpy, no I/O.

Every probability here is P(response 1 better) for one HS3 (or MT-Bench) pair: order "12" shows
response 1 as Response A, so it uses p_a; order "21" shows it as Response B, so it uses 1 - p_a.
Probabilities are clipped to [0.01, 0.99] before any metric (docs/plan.md). ``y`` is 1 when the
human majority prefers response 1.
"""
from __future__ import annotations

import numpy as np

CLIP = (0.01, 0.99)
N_BINS = 15
N_BOOT = 1000
SEED = 0


def clip(p):
    return np.clip(np.asarray(p, dtype=float), *CLIP)


def p_first(p_a: float, order: str) -> float:
    """P(response 1 better) from one call's P(Response A better)."""
    if order == "12":
        return float(p_a)
    if order == "21":
        return 1.0 - float(p_a)
    raise ValueError(order)


def accuracy(p, y):
    """Agreement with the label; p == 0.5 (no preference) counts as half right."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    hit = np.where(p > 0.5, y, np.where(p < 0.5, 1 - y, 0.5))
    return float(hit.mean()) if len(p) else float("nan")


def brier(p, y):
    p, y = clip(p), np.asarray(y, float)
    return float(((p - y) ** 2).mean()) if len(p) else float("nan")


def log_loss(p, y):
    p, y = clip(p), np.asarray(y, float)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()) if len(p) else float("nan")


def bin_index(p, n_bins: int = N_BINS):
    """Equal-width bins on [0, 1]; p == 1 goes into the last bin."""
    return np.minimum((np.asarray(p, float) * n_bins).astype(int), n_bins - 1)


def reliability(p, y, n_bins: int = N_BINS):
    """Per bin: (lo, hi, n, mean predicted, observed share of y == 1). Empty bins have n == 0."""
    p, y = clip(p), np.asarray(y, float)
    idx = bin_index(p, n_bins)
    rows = []
    for b in range(n_bins):
        m = idx == b
        n = int(m.sum())
        rows.append((b / n_bins, (b + 1) / n_bins, n,
                     float(p[m].mean()) if n else float("nan"), float(y[m].mean()) if n else float("nan")))
    return rows


def ece(p, y, n_bins: int = N_BINS):
    """Binary expected calibration error of P(response 1 better), equal-width bins."""
    p, y = clip(p), np.asarray(y, float)
    if not len(p):
        return float("nan")
    idx = bin_index(p, n_bins)
    sp = np.bincount(idx, weights=p, minlength=n_bins)
    sy = np.bincount(idx, weights=y, minlength=n_bins)
    return float(np.abs(sp - sy).sum() / len(p))


def auroc(p, y):
    """Mann-Whitney AUROC with average ranks for ties; nan if one class is missing."""
    p, y = np.asarray(p, float), np.asarray(y, int)
    n1, n0 = int(y.sum()), int((1 - y).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    order = np.argsort(p, kind="mergesort")
    ranks = np.empty(len(p))
    sp = p[order]
    i = 0
    while i < len(sp):  # average rank over each run of tied values
        j = i
        while j + 1 < len(sp) and sp[j + 1] == sp[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def mean_confidence(p):
    p = clip(p)
    return float(np.maximum(p, 1 - p).mean()) if len(p) else float("nan")


def platt_fit(p, y, iters: int = 100):
    """Fit sigmoid(a * logit(p) + b) to y by Newton's method (tiny ridge for separable data)."""
    p, y = clip(p), np.asarray(y, float)
    x = np.log(p / (1 - p))
    X = np.stack([x, np.ones_like(x)], 1)
    w = np.array([1.0, 0.0])
    for _ in range(iters):
        q = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (q - y) + 1e-6 * w
        H = (X * (q * (1 - q))[:, None]).T @ X + 1e-6 * np.eye(2)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-10:
            break
    return float(w[0]), float(w[1])


def platt_apply(p, a: float, b: float):
    p = clip(p)
    return 1 / (1 + np.exp(-(a * np.log(p / (1 - p)) + b)))


def bootstrap(stat, *arrays, n: int = N_BOOT, seed: int = SEED):
    """Percentile 95% CI of ``stat(*arrays)`` resampling rows (pairs) together, so a statistic of
    two judges on the same pairs is a paired bootstrap."""
    arrays = [np.asarray(a) for a in arrays]
    m = len(arrays[0])
    if m == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    vals = np.empty(n)
    for k in range(n):
        i = rng.integers(0, m, m)
        vals[k] = stat(*(a[i] for a in arrays))
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return float(lo), float(hi)
