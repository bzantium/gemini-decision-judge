"""Raw run JSONL -> results/*.tsv -> the AUTO tables in docs/results.md and docs/checks.md.
Nothing is typed by hand, and any partial state of a run folder works (the tables say how many
pairs they cover).

    python analysis/summary.py results/raw/<RUN_TAG> [results/raw/<RUN_TAG2> ...]
    bash scripts/summarize.sh <RUN_TAG>          # the same, then the figures

Each table is a function in TABLES that takes the loaded records and returns (header, rows). Rows
carry a ``source`` column (run tag and file) where a row comes from one file. Each docs file holds
a table between ``<!-- AUTO:<name> -->`` and ``<!-- /AUTO:<name> -->``; a rerun replaces exactly
that block and leaves the hand-written text around it. Definitions (docs/plan.md):

- p1 = P(response 1 better): order "12" uses the call's P(Response A better), order "21" uses
  1 - P(A). D1's P(A) is ``probabilities["A"]``; FL's is its ``p_a`` field (0-100) / 100.
  Clipped to [0.01, 0.99]. The order-averaged p1 is the mean of the two clipped calls.
- accuracy counts an order-averaged p1 of exactly 0.5 as half right; a call's verdict is the
  parser's (D1: the larger probability; FL: p_a, or ``better`` when p_a is 50).
- flip: the response a judge picks changes when the order is swapped.
- paired numbers use only pairs where both judges have both orders; 95% CIs are a 1,000-sample
  paired bootstrap over pairs (seed 0).
"""
from __future__ import annotations

import csv
import glob
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import metrics as M  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
DOCS = [os.path.join(ROOT, "docs", "results.md"), os.path.join(ROOT, "docs", "checks.md")]

D1, FL = "D1", "FL"
EXP_JUDGE = {"E1": D1, "E2": FL, "E5": D1, "E8": FL, "E3": FL, "E4_d1": D1, "E4_fl": FL}
PLANNED = {"E1": 2000, "E2": 2000, "E5": 430, "E8": 200, "E3": 300, "E4_d1": 800, "E4_fl": 800}

# docs/plan.md (pricing page, 2026-12-03): USD per 1M tokens at paid-tier list prices.
PRICE = {D1: {"in": 0.10, "out": 0.0}, FL: {"in": 0.30, "out": 2.50}}
# Free-tier limits per project. D1: rate-limits page. FL: the 429 seen on 2026-12-03
# (fl_limits.jsonl, GenerateRequestsPerDayPerProjectPerModel-FreeTier = 500); no per-minute limit
# was hit at 10 RPM and none is documented, so only the daily one is used.
LIMITS = {D1: {"rpm": 200, "tpm": 50_000, "rpd": 10_000}, FL: {"rpd": 500}}

E5_CONDITIONS = [
    ("a", "alone"),
    ("a2", "alone, repeated back to back (noise floor)"),
    ("d", "+99 related questions on the same pair"),
    ("c", "+99 unrelated short questions"),
    ("f", "+999 unrelated short questions (30 pairs)"),
]


# ----------------------------------------------------------------------------------- loading
def read_jsonl(path):
    out = []
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except json.JSONDecodeError:  # a torn last line while a runner is writing
                        pass
    except FileNotFoundError:
        pass
    return out


class Records:
    """Every record of the given run folders. ``ok[exp]`` keeps the last ok record per request id
    (a later tag wins), ``all[exp]`` every record (failures included)."""

    def __init__(self, dirs):
        self.dirs = [os.path.normpath(d) for d in dirs]
        self.ok, self.all, self.limits, self.meta = {}, {}, [], []
        for d in self.dirs:
            tag = os.path.basename(d)
            for p in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
                name = os.path.basename(p)[: -len(".jsonl")]
                if name.endswith(".meta"):
                    self.meta += [(tag, name, m) for m in read_jsonl(p)]
                    continue
                if name == "fl_limits":
                    self.limits += read_jsonl(p)
                    continue
                if name not in EXP_JUDGE:
                    continue
                for r in read_jsonl(p):
                    r["_source"] = f"{tag}/{name}.jsonl"
                    self.all.setdefault(name, []).append(r)
                    if r.get("ok"):
                        self.ok.setdefault(name, {})[r["rid"]] = r

    def exp(self, name):
        return list(self.ok.get(name, {}).values())


def p_a(rec) -> float | None:
    """P(Response A better) of one ok record, or None if it did not parse."""
    parsed = rec.get("parsed")
    if not parsed or rec.get("parse_error"):
        return None
    if EXP_JUDGE[rec["exp"]] == FL and parsed.get("p_a_raw") is not None:
        return float(parsed["p_a_raw"]) / 100
    return float(parsed["p_a"])


def chosen(rec) -> int | None:
    """Which response (1 or 2) the call picked."""
    v = (rec.get("parsed") or {}).get("verdict")
    if v not in ("A", "B"):
        return None
    return 1 if (v == "A") == (rec["order"] == "12") else 2


def pairs(recs, condition="main", sample=1):
    """pair_id -> {"y", "p": {order: clipped p1}, "c": {order: chosen}, "rec": {order: record}}."""
    out = {}
    for r in recs:
        if r.get("condition", "main") != condition or r.get("sample", 1) != sample:
            continue
        pa = p_a(r)
        if pa is None:
            continue
        e = out.setdefault(r["pair_id"], {"y": int(r["label"]), "p": {}, "c": {}, "rec": {}})
        e["p"][r["order"]] = float(M.clip(M.p_first(pa, r["order"])))
        e["c"][r["order"]] = chosen(r)
        e["rec"][r["order"]] = r
    return out


def complete(prs):
    return {k: v for k, v in prs.items() if len(v["p"]) == 2}


def arrays(prs, ids):
    """Order-averaged p1, labels, flips for the given pair ids."""
    p = np.array([(prs[i]["p"]["12"] + prs[i]["p"]["21"]) / 2 for i in ids])
    y = np.array([prs[i]["y"] for i in ids])
    flip = np.array([prs[i]["c"]["12"] != prs[i]["c"]["21"] for i in ids], dtype=float)
    return p, y, flip


def r4(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 4)


def ci(lo_hi, nd=4):
    lo, hi = lo_hi
    if np.isnan(lo):
        return ""
    return f"[{lo:.{nd}f}, {hi:.{nd}f}]"


# ------------------------------------------------------------------------------- body tables
def progress(R):
    header = ["exp", "judge", "ok_requests", "planned", "failed_records", "first_call_utc", "last_call_utc", "source"]
    rows = []
    for exp in EXP_JUDGE:
        recs = R.all.get(exp, [])
        if not recs:
            continue
        ts = sorted(r["t_start"] for r in recs if r.get("t_start"))
        rows.append([exp, EXP_JUDGE[exp], len(R.ok.get(exp, {})), PLANNED[exp],
                     sum(1 for r in recs if not r.get("ok")), ts[0][:19] if ts else "",
                     ts[-1][:19] if ts else "", recs[0]["_source"]])  # fmt: skip
    return header, rows


def _judges(R, d1_exp="E1", fl_exp="E2"):
    d1, fl = complete(pairs(R.exp(d1_exp))), complete(pairs(R.exp(fl_exp)))
    common = sorted(set(d1) & set(fl))
    return d1, fl, common


def headline(R, d1_exp="E1", fl_exp="E2"):
    """Order-averaged metrics per judge on the pairs both judges completed."""
    d1, fl, common = _judges(R, d1_exp, fl_exp)
    header = ["judge", "pairs", "accuracy", "brier", "log_loss", "ece_15", "auroc", "flip_rate",
              "mean_confidence", "no_preference", "source"]
    rows = []
    for name, prs, exp in ((D1, d1, d1_exp), (FL, fl, fl_exp)):
        if not common:
            break
        p, y, flip = arrays(prs, common)
        rows.append([name, len(common), r4(M.accuracy(p, y)), r4(M.brier(p, y)), r4(M.log_loss(p, y)),
                     r4(M.ece(p, y)), r4(M.auroc(p, y)), r4(flip.mean()), r4(M.mean_confidence(p)),
                     int((p == 0.5).sum()), prs[common[0]]["rec"]["12"]["_source"]])  # fmt: skip
    return header, rows


PAIRED = [("accuracy", M.accuracy), ("brier", M.brier), ("log_loss", M.log_loss), ("ece_15", M.ece),
          ("auroc", M.auroc), ("mean_confidence", lambda p, y: M.mean_confidence(p))]


def paired(R, d1_exp="E1", fl_exp="E2"):
    """D1, FL and D1 minus FL with paired bootstrap 95% CIs, on the common pairs."""
    d1, fl, common = _judges(R, d1_exp, fl_exp)
    header = ["metric", "pairs", "d1", "d1_ci", "fl", "fl_ci", "d1_minus_fl", "diff_ci"]
    if not common:
        return header, []
    pd, y, fd = arrays(d1, common)
    pf, _, ff = arrays(fl, common)
    rows = []
    for name, f in PAIRED:
        a, b = f(pd, y), f(pf, y)
        rows.append([name, len(common), r4(a), ci(M.bootstrap(f, pd, y)), r4(b), ci(M.bootstrap(f, pf, y)),
                     r4(a - b), ci(M.bootstrap(lambda p1, p2, yy: f(p1, yy) - f(p2, yy), pd, pf, y))])  # fmt: skip
    mean = lambda x: float(np.mean(x))  # noqa: E731
    rows.append(["flip_rate", len(common), r4(fd.mean()), ci(M.bootstrap(mean, fd)), r4(ff.mean()),
                 ci(M.bootstrap(mean, ff)), r4(fd.mean() - ff.mean()),
                 ci(M.bootstrap(lambda a, b: float(np.mean(a) - np.mean(b)), fd, ff))])  # fmt: skip
    return header, rows


def reliability(R, d1_exp="E1", fl_exp="E2"):
    """15 equal-width bins of the order-averaged p1, per judge, on the common pairs."""
    d1, fl, common = _judges(R, d1_exp, fl_exp)
    header = ["judge", "bin", "lo", "hi", "n", "mean_p", "observed"]
    rows = []
    for name, prs in ((D1, d1), (FL, fl)):
        if not common:
            break
        p, y, _ = arrays(prs, common)
        for b, (lo, hi, n, mp, ob) in enumerate(M.reliability(p, y)):
            rows.append([name, b, round(lo, 4), round(hi, 4), n, r4(mp) if n else "", r4(ob) if n else ""])
    return header, rows


def _lengths():
    """pair_id -> (chars of response 1, chars of response 2) from the cached HS3 file, if present."""
    try:
        sys.path.insert(0, os.path.join(ROOT, "bench"))
        import data as D

        if not D.HS3_FILE.exists():
            return {}
        return {p["pair_id"]: (len(p["r1"]), len(p["r2"]), p["label"]) for p in D.hs3_all()}
    except Exception:  # noqa: BLE001  (no data in a fresh clone: the table is just empty)
        return {}


LENGTHS = _lengths


def length_baseline(R):
    """Longer response wins (by characters), against the human label."""
    lens = LENGTHS()
    header = ["pairs", "n", "longer_wins_accuracy"]
    if not lens:
        return header, []

    def acc(ids):
        ids = [i for i in ids if i in lens]
        hit = [0.5 if lens[i][0] == lens[i][1] else float((lens[i][0] > lens[i][1]) == (lens[i][2] == 1)) for i in ids]
        return len(ids), r4(np.mean(hit)) if hit else None

    _, _, common = _judges(R)
    rows = [["all 1,920 non-tie HS3 validation pairs", *acc(list(lens))]]
    try:
        import data as D

        rows.append(["the 1,000 sampled pairs", *acc([p["pair_id"] for p in D.hs3_sample()])])
    except Exception:  # noqa: BLE001
        pass
    if common:
        rows.append(["pairs in the headline table", *acc(common)])
    return header, rows


def _probs(rec):
    return ((rec.get("answers") or {}).get("pref_choice") or {}).get("probabilities")


def e5_independence(R):
    """Is pref_choice bitwise the same alone and beside other questions?"""
    e5 = R.exp("E5")
    base = {r["pair_id"]: r for r in e5 if r["condition"] == "a"}
    header = ["condition", "what is in the request", "pairs", "bitwise_same_as_alone", "choice_changed",
              "max_abs_diff_p_a", "mean_input_tokens"]
    rows = []
    tok = lambda c: round(float(np.mean([_tokens(r)[0] for r in e5 if r["condition"] == c])), 1)  # noqa: E731
    for cond, desc in E5_CONDITIONS:
        if cond == "a":
            rows.append([cond, desc, len(base), "", "", "", tok(cond)])
            continue
        other = {r["pair_id"]: r for r in e5 if r["condition"] == cond}
        ids = sorted(set(base) & set(other))
        same = changed = 0
        diff = 0.0
        for i in ids:
            pa, pb = _probs(base[i]), _probs(other[i])
            if not pa or not pb:
                continue
            same += pa == pb
            changed += base[i]["answers"]["pref_choice"].get("choice") != other[i]["answers"]["pref_choice"].get("choice")
            diff = max(diff, abs(float(pa["A"]) - float(pb["A"])))
        rows.append([cond, desc, len(ids), *((same, changed, f"{diff:.3g}") if ids else ("", "", "")), tok(cond)])
    return header, rows


def _tokens(rec):
    """(input tokens, output tokens incl. thoughts) billed for one call."""
    u = rec.get("usage") or {}
    if EXP_JUDGE[rec["exp"]] == D1:
        return u.get("total_input_tokens") or 0, u.get("total_output_tokens") or 0
    return u.get("prompt_token_count") or 0, (u.get("candidates_token_count") or 0) + (u.get("thoughts_token_count") or 0)


def _usd(judge, rec):
    i, o = _tokens(rec)
    return (i * PRICE[judge]["in"] + o * PRICE[judge]["out"]) / 1e6


def e7_cost(R):
    """USD per verdict at paid list prices from billed tokens, on the common pairs."""
    d1, fl, common = _judges(R)
    header = ["judge", "pairs", "mean_input_tokens", "mean_output_tokens", "usd_per_call", "usd_per_pair_both_orders",
              "usd_per_1000_pairs", "fl_over_d1_median_per_pair"]
    if not common:
        return header, []
    per_pair = {}
    rows = []
    for name, prs in ((D1, d1), (FL, fl)):
        recs = [prs[i]["rec"][o] for i in common for o in ("12", "21")]
        toks = np.array([_tokens(r) for r in recs], float)
        per_pair[name] = np.array([_usd(name, prs[i]["rec"]["12"]) + _usd(name, prs[i]["rec"]["21"]) for i in common])
        rows.append([name, len(common), round(toks[:, 0].mean(), 1), round(toks[:, 1].mean(), 2),
                     f"{np.mean([_usd(name, r) for r in recs]):.3g}", f"{per_pair[name].mean():.3g}",
                     round(1000 * per_pair[name].mean(), 4), ""])  # fmt: skip
    ratio = float(np.median(per_pair[FL] / per_pair[D1]))
    rows[1][-1] = round(ratio, 2)
    rows[0][-1] = round(ratio, 2)
    return header, rows


def e7_throughput(R):
    """Requests a free key allows per day, from the limits and measured tokens per request."""
    header = ["judge", "limits_used", "mean_tokens_per_request", "binding_limit", "requests_per_day",
              "verdicts_per_day_one_order", "pairs_per_day_both_orders"]
    rows = []
    for name, exp in ((D1, "E1"), (FL, "E2")):
        recs = R.exp(exp)
        if not recs:
            continue
        tok = float(np.mean([sum(_tokens(r)) for r in recs]))
        lim = LIMITS[name]
        if name == FL and R.limits:  # the observed daily limit, when the 429 was seen
            day = [x["value"] for x in R.limits if x.get("per") == "day" and isinstance(x.get("value"), int)]
            if day:
                lim = {**lim, "rpd": min(day)}
        bounds = {"RPD": lim["rpd"]}
        if "rpm" in lim:
            bounds["RPM"] = lim["rpm"] * 1440
        if "tpm" in lim:
            bounds["TPM"] = int(lim["tpm"] * 1440 / tok)
        bind = min(bounds, key=bounds.get)
        per_day = bounds[bind]
        rows.append([name, ", ".join(f"{k}={v:,}" for k, v in lim.items()), round(tok, 1), bind,
                     per_day, per_day, per_day // 2])  # fmt: skip
    return header, rows


def order_swap(R):
    """How far each judge's P(response 1 better) moves when the order is swapped, on the common
    pairs: flips, pairs whose two orders differ by 0.5 or more, and pairs that go from one end
    (<= 0.2) to the other (>= 0.8); among the flipped pairs, the median gap between the two orders
    and the share with both orders inside [0.35, 0.65]."""
    d1, fl, common = _judges(R)
    header = ["judge", "pairs", "flips", "flip_rate", "gap_ge_0_5", "end_to_end", "median_gap", "max_gap",
              "flipped_median_gap", "flipped_near_half"]
    rows = []
    for name, prs in ((D1, d1), (FL, fl)):
        if not common:
            break
        a = np.array([prs[i]["p"]["12"] for i in common])
        b = np.array([prs[i]["p"]["21"] for i in common])
        _, _, flip = arrays(prs, common)
        gap = np.abs(a - b)
        ends = ((a <= 0.2) & (b >= 0.8)) | ((a >= 0.8) & (b <= 0.2))
        f = flip.astype(bool)
        near = (np.abs(a - 0.5) <= 0.15) & (np.abs(b - 0.5) <= 0.15)
        rows.append([name, len(common), int(flip.sum()), r4(flip.mean()), int((gap >= 0.5).sum()),
                     int(ends.sum()), r4(np.median(gap)), r4(gap.max()), r4(np.median(gap[f])),
                     r4(near[f].mean())])  # fmt: skip
    return header, rows


def order_grid(R, bins=10):
    """Pairs per cell of (p1 with response 1 shown first, p1 with it shown second), 10 x 10 equal
    bins on [0, 1], per judge, on the common pairs. The data of figure order_swap."""
    d1, fl, common = _judges(R)
    header = ["judge", "bin_12", "bin_21", "lo_12", "lo_21", "n"]
    rows = []
    for name, prs in ((D1, d1), (FL, fl)):
        if not common:
            break
        a = np.array([prs[i]["p"]["12"] for i in common])
        b = np.array([prs[i]["p"]["21"] for i in common])
        h, _, _ = np.histogram2d(a, b, bins=bins, range=[[0, 1], [0, 1]])
        for i in range(bins):
            for j in range(bins):
                if h[i, j]:
                    rows.append([name, i, j, round(i / bins, 2), round(j / bins, 2), int(h[i, j])])
    return header, rows


# ------------------------------------------------------------------------------ check tables
def e8_repeat(R):
    """FL repeat noise: E8 repeats E2's request on the 100 E5 pairs, both orders."""
    e2 = {(r["pair_id"], r["order"]): r for r in R.exp("E2")}
    rep = [(e2[(r["pair_id"], r["order"])], r) for r in R.exp("E8") if (r["pair_id"], r["order"]) in e2]
    header = ["calls", "verdict_changed", "mean_abs_p_a_change", "same_text", "fl_flip_rate_same_pairs", "pairs"]
    if not rep:
        return header, []
    vchg = [chosen(a) != chosen(b) for a, b in rep]
    dp = [abs(p_a(a) - p_a(b)) for a, b in rep if p_a(a) is not None and p_a(b) is not None]
    fl = complete(pairs(R.exp("E2")))
    ids = sorted({a["pair_id"] for a, _ in rep} & set(fl))
    _, _, flip = arrays(fl, ids) if ids else (None, None, np.array([]))
    return header, [[len(rep), r4(np.mean(vchg)), r4(np.mean(dp)), r4(np.mean([a.get("text") == b.get("text") for a, b in rep])),
                     r4(flip.mean()) if len(flip) else None, len(ids)]]  # fmt: skip


def e8_decomp(R):
    """FL repeat noise next to its order swap on the same 100 pairs. 'repeat': each E8 call against
    the E2 call with the same pair and order (200 comparisons). 'swap': each pair's two E2 orders
    (100 comparisons). Counts compare P(response 1 better) of two calls: the picked response
    changes, the two differ by 0.5 or more, or one is <= 0.2 and the other >= 0.8."""
    e2 = {(r["pair_id"], r["order"]): r for r in R.exp("E2")}
    rep = [(e2[(r["pair_id"], r["order"])], r) for r in R.exp("E8") if (r["pair_id"], r["order"]) in e2]
    header = ["comparison", "comparisons", "pick_changed", "gap_ge_0_5", "end_to_end", "pick_changed_rate",
              "end_to_end_rate"]
    if not rep:
        return header, []

    def p1(rec):
        return float(M.clip(M.p_first(p_a(rec), rec["order"])))

    def row(name, two):
        a = np.array([p1(x) for x, _ in two])
        b = np.array([p1(y) for _, y in two])
        ch = sum(chosen(x) != chosen(y) for x, y in two)
        g = np.abs(a - b)
        ends = ((a <= 0.2) & (b >= 0.8)) | ((a >= 0.8) & (b <= 0.2))
        return [name, len(two), int(ch), int((g >= 0.5).sum()), int(ends.sum()), r4(ch / len(two)),
                r4(ends.sum() / len(two))]

    ids = sorted({x["pair_id"] for x, _ in rep})
    swap = [(e2[(i, "12")], e2[(i, "21")]) for i in ids if (i, "12") in e2 and (i, "21") in e2]
    return header, [row("repeat, same order (E8 vs E2)", rep), row("order swapped (E2, same pairs)", swap)]


def e4_headline(R):
    return headline(R, "E4_d1", "E4_fl")


def e4_paired(R):
    return paired(R, "E4_d1", "E4_fl")


def single_order(R):
    """Each order alone, and one random order per pair (seed 0), on the common pairs."""
    d1, fl, common = _judges(R)
    header = ["judge", "view", "pairs", "accuracy", "brier", "ece_15", "log_loss", "auroc"]
    rows = []
    if not common:
        return header, rows
    pick = np.random.default_rng(M.SEED).integers(0, 2, len(common))
    for name, prs in ((D1, d1), (FL, fl)):
        views = {"order 12 only": [prs[i]["p"]["12"] for i in common],
                 "order 21 only": [prs[i]["p"]["21"] for i in common],
                 "one random order": [prs[i]["p"][("12", "21")[k]] for i, k in zip(common, pick)],
                 "order-averaged": list(arrays(prs, common)[0])}
        y = np.array([prs[i]["y"] for i in common])
        for view, p in views.items():
            p = np.array(p)
            rows.append([name, view, len(common), r4(M.accuracy(p, y)), r4(M.brier(p, y)), r4(M.ece(p, y)),
                         r4(M.log_loss(p, y)), r4(M.auroc(p, y))])  # fmt: skip
    return header, rows


def platt(R):
    """Platt fit on a random half of the common pairs (seed 0), scored on the other half."""
    d1, fl, common = _judges(R)
    header = ["judge", "fit_pairs", "eval_pairs", "ece_raw", "ece_platt", "brier_raw", "brier_platt", "a", "b"]
    rows = []
    if len(common) < 20:
        return header, rows
    perm = np.random.default_rng(M.SEED).permutation(len(common))
    fit, ev = perm[: len(common) // 2], perm[len(common) // 2:]
    for name, prs in ((D1, d1), (FL, fl)):
        p, y, _ = arrays(prs, common)
        a, b = M.platt_fit(p[fit], y[fit])
        q = M.platt_apply(p[ev], a, b)
        rows.append([name, len(fit), len(ev), r4(M.ece(p[ev], y[ev])), r4(M.ece(q, y[ev])),
                     r4(M.brier(p[ev], y[ev])), r4(M.brier(q, y[ev])), round(a, 3), round(b, 3)])  # fmt: skip
    return header, rows


def latency(R):
    """Per-call latency of ok calls: client wall time and the server-timing header."""
    header = ["exp", "judge", "calls", "client_p50_ms", "client_p90_ms", "server_p50_ms", "server_p90_ms"]
    rows = []
    for exp in ("E1", "E2", "E4_d1", "E4_fl"):
        recs = R.exp(exp)
        if not recs:
            continue
        c = np.array([r["latency_ms"] for r in recs if r.get("latency_ms") is not None])
        s = np.array([r["server_timing_ms"] for r in recs if r.get("server_timing_ms") is not None])
        q = lambda x, k: round(float(np.percentile(x, k)), 1) if len(x) else None  # noqa: E731
        rows.append([exp, EXP_JUDGE[exp], len(recs), q(c, 50), q(c, 90), q(s, 50), q(s, 90)])
    return header, rows


def fl_outputs(R):
    """FL's verbalized p_a: conflicts with its own verdict, 50s, unparsed outputs, common values."""
    header = ["exp", "calls", "p_a_contradicts_better", "p_a_is_50", "unparsed", "p_a_0_or_100", "most_common_p_a"]
    rows = []
    for exp in ("E2", "E8", "E4_fl"):
        recs = R.exp(exp)
        if not recs:
            continue
        raw = [(r.get("parsed") or {}).get("p_a_raw") for r in recs if r.get("parsed")]
        vals, counts = np.unique([v for v in raw if v is not None], return_counts=True)
        top = sorted(zip(counts, vals), reverse=True)[:6]
        rows.append([exp, len(recs), sum(1 for r in recs if (r.get("parsed") or {}).get("conflict")),
                     sum(1 for v in raw if v == 50), sum(1 for r in recs if r.get("parse_error") or not r.get("parsed")),
                     sum(1 for v in raw if v in (0, 100)), " ".join(f"{v}:{c}" for c, v in top)])  # fmt: skip
    return header, rows


def failures(R):
    """Failed records (429s, 5xx, timeouts) per experiment and status."""
    groups = {}
    for exp, recs in R.all.items():
        for r in recs:
            if r.get("ok"):
                continue
            k = (exp, str(r.get("status")), (r.get("quota") or {}).get("violations", [{}])[0].get("quota_id", "") if r.get("quota") else "")
            g = groups.setdefault(k, [0, r.get("t_start", "")[:19], r["_source"]])
            g[0] += 1
    rows = [[e, s, q, n, t, src] for (e, s, q), (n, t, src) in sorted(groups.items())]
    return ["exp", "status", "quota_id", "records", "first_utc", "source"], rows


TABLES = {  # name -> function; the name is the TSV file and the AUTO key
    "progress": progress, "headline": headline, "paired": paired, "reliability": reliability,
    "length_baseline": length_baseline, "order_swap": order_swap, "order_grid": order_grid,
    "e5_independence": e5_independence, "e7_cost": e7_cost,
    "e7_throughput": e7_throughput, "e8_repeat": e8_repeat, "e8_decomp": e8_decomp, "e4_headline": e4_headline,
    "e4_paired": e4_paired, "single_order": single_order, "platt": platt, "latency": latency,
    "fl_outputs": fl_outputs, "failures": failures,
}


# ------------------------------------------------------------------------------------ plumbing
def env(R):
    """results/env.tsv: provenance of every runner process, from <exp>.meta.jsonl."""
    header = ["source", "git_sha", "time", "platform", "python", "versions", "env"]
    rows = []
    for tag, name, m in R.meta:
        rows.append([f"{tag}/{name}.jsonl", m.get("git_sha", ""), m.get("time", ""), m.get("platform", ""),
                     m.get("python", ""), " ".join(f"{k}={v}" for k, v in m.get("versions", {}).items()),
                     " ".join(f"{k}={v}" for k, v in m.get("env", {}).items())])  # fmt: skip
    return header, rows


def write_tsv(name, header, rows):
    os.makedirs(RES, exist_ok=True)
    path = os.path.join(RES, f"{name}.tsv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(["" if v is None else v for v in r] for r in rows)
    return path


def md_table(header, rows):
    def cell(v):
        if v is None:
            return ""
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return f"{v:,}"  # thousands with commas, ints and floats alike
        return " ".join(str(v).split()).replace("|", "\\|")  # one line, no stray column breaks
    num = [bool(rows) and all(isinstance(r[i], (int, float)) or r[i] is None for r in rows) for i in range(len(header))]
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---:" if n else "---" for n in num) + "|"]  # fmt: skip
    out += ["| " + " | ".join(cell(v) for v in r) + " |" for r in rows]
    return "\n".join(out)


def refresh_docs(tables, docs=None):
    """Replace each AUTO block found in the docs files; returns the names refreshed."""
    done = []
    for doc in docs or DOCS:
        if not os.path.exists(doc):
            continue
        text = open(doc).read()
        for name, (header, rows) in tables.items():
            pat = re.compile(rf"(<!-- AUTO:{re.escape(name)} -->).*?(<!-- /AUTO:{re.escape(name)} -->)", re.S)
            if pat.search(text):
                table = md_table(header, rows) if rows else "(no rows)"
                text = pat.sub(lambda m: f"{m.group(1)}\n{table}\n{m.group(2)}", text)
                done.append(name)
        open(doc, "w").write(text)
    return done


def main(dirs):
    if not dirs:
        sys.exit("usage: python analysis/summary.py results/raw/<RUN_TAG> [...]")
    R = Records(dirs)
    tables = {name: fn(R) for name, fn in TABLES.items()}
    for name, (header, rows) in {**tables, "env": env(R)}.items():
        print("wrote", write_tsv(name, header, rows), f"({len(rows)} rows)")
    print("refreshed AUTO blocks:", ", ".join(refresh_docs(tables)) or "none")
    return tables


if __name__ == "__main__":
    main(sys.argv[1:])
