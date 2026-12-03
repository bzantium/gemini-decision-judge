"""CPU tests for analysis/: scoring rules and the record -> table code, on tiny synthetic records."""
import json
import math
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import metrics as M  # noqa: E402
import summary as S  # noqa: E402


# ------------------------------------------------------------------------------- synthetic runs
def d1(pid, order, pa, label=1, cond="main", exp="E1", tokens=1000, probs=None):
    probs = probs or {"A": pa, "B": 1 - pa}
    return {"rid": f"{exp}:{pid}:{order}" + ("" if cond == "main" else f":{cond}"), "exp": exp,
            "model": "gemini-decision-1", "pair_id": pid, "label": label, "order": order, "condition": cond,
            "sample": 1, "ok": True, "status": 200, "t_start": "2026-12-03T00:00:00+00:00",
            "latency_ms": 300.0, "server_timing_ms": 280.0,
            "usage": {"total_input_tokens": tokens, "total_output_tokens": 0}, "billed_tokens": tokens,
            "answers": {"pref_choice": {"choice": "A" if probs["A"] > probs["B"] else "B", "probabilities": probs}},
            "parsed": {"p_a": probs["A"], "verdict": "A" if probs["A"] > probs["B"] else "B"}}


def fl(pid, order, raw, label=1, exp="E2", better=None, sample=1):
    better = better or ("A" if raw >= 50 else "B")
    verdict = "A" if raw > 50 else ("B" if raw < 50 else better)
    return {"rid": f"{exp}:{pid}:{order}", "exp": exp, "model": "gemini-3.5-flash-lite", "pair_id": pid,
            "label": label, "order": order, "condition": "main", "sample": sample, "ok": True, "status": 200,
            "t_start": "2026-12-03T00:00:00+00:00", "latency_ms": 700.0, "server_timing_ms": 650.0,
            "usage": {"prompt_token_count": 1000, "candidates_token_count": 20, "total_token_count": 1020},
            "text": json.dumps({"better": better, "p_a": raw}),
            "parsed": {"better": better, "p_a": raw / 100, "p_a_raw": raw,
                       "conflict": (better == "A") != (raw >= 50) and raw != 50, "verdict": verdict}}


def write(run, name, recs, torn=False):
    run.mkdir(parents=True, exist_ok=True)
    with open(run / f"{name}.jsonl", "a") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
        if torn:
            f.write('{"rid": "half a line')


@pytest.fixture
def run(tmp_path):
    """Three pairs: p1 judged in both orders by both judges, p2 only in one order by FL, a failure."""
    r = tmp_path / "raw" / "t1"
    write(r, "E1", [d1("p1", "12", 0.8), d1("p1", "21", 0.3), d1("p2", "12", 0.4, label=0),
                    d1("p2", "21", 0.7, label=0), d1("p3", "12", 0.995, label=0), d1("p3", "21", 0.995, label=0)])
    write(r, "E2", [fl("p1", "12", 90), fl("p1", "21", 20), fl("p2", "12", 30, label=0),
                    fl("p3", "12", 100, label=0), fl("p3", "21", 0, label=0),
                    {"rid": "E2:p2:21", "exp": "E2", "ok": False, "status": 429, "t_start": "2026-12-03T00:49:26+00:00",
                     "quota": {"violations": [{"quota_id": "PerDay", "per": "day", "value": 500}]}}], torn=True)
    write(r, "fl_limits", [{"per": "day", "value": 500, "quota_id": "PerDay"}])
    return r


# ------------------------------------------------------------------------------------- metrics
def test_p_first_and_clip():
    assert M.p_first(0.8, "12") == 0.8 and M.p_first(0.8, "21") == pytest.approx(0.2)
    assert list(M.clip([0.0, 0.5, 1.0])) == [0.01, 0.5, 0.99]
    with pytest.raises(ValueError):
        M.p_first(0.5, "ab")


def test_scores_by_hand():
    p, y = np.array([0.9, 0.2, 0.5]), np.array([1, 1, 0])
    assert M.accuracy(p, y) == pytest.approx((1 + 0 + 0.5) / 3)
    assert M.brier(p, y) == pytest.approx((0.01 + 0.64 + 0.25) / 3)
    assert M.log_loss(p, y) == pytest.approx(-(math.log(0.9) + math.log(0.2) + math.log(0.5)) / 3)
    assert M.mean_confidence(p) == pytest.approx((0.9 + 0.8 + 0.5) / 3)


def test_ece_and_bins():
    # every pair in one bin, predicted 0.7, observed 0.7: calibrated
    p, y = np.full(10, 0.7), np.array([1] * 7 + [0] * 3)
    assert M.ece(p, y) == pytest.approx(0.0)
    # predicted 0.9, observed 0.5 in one bin; predicted 0.1, observed 0.1 in another
    p = np.array([0.9] * 10 + [0.1] * 10)
    y = np.array([1] * 5 + [0] * 5 + [1] + [0] * 9)
    assert M.ece(p, y) == pytest.approx(0.5 * 0.4 + 0.5 * 0.0)
    assert M.bin_index([0.0, 1 / 15, 0.999, 1.0]).tolist() == [0, 1, 14, 14]
    rows = M.reliability(p, y)
    assert len(rows) == 15 and sum(r[2] for r in rows) == 20
    assert rows[13][2] == 10 and rows[13][3] == pytest.approx(0.9) and rows[13][4] == pytest.approx(0.5)


def test_auroc():
    assert M.auroc([0.1, 0.2, 0.8, 0.9], [0, 0, 1, 1]) == 1.0
    assert M.auroc([0.5, 0.5, 0.5, 0.5], [0, 1, 0, 1]) == 0.5
    assert M.auroc([0.9, 0.1], [0, 1]) == 0.0
    assert math.isnan(M.auroc([0.3, 0.4], [1, 1]))


def test_platt_recovers_a_known_sharpening():
    rng = np.random.default_rng(1)
    z = rng.normal(0, 1.5, 4000)
    y = (rng.random(4000) < 1 / (1 + np.exp(-2 * z))).astype(int)  # true log-odds are 2 * z
    p = 1 / (1 + np.exp(-z))  # an underconfident judge: half the true log-odds
    a, b = M.platt_fit(p, y)
    assert a == pytest.approx(2, abs=0.25) and abs(b) < 0.15
    assert M.ece(M.platt_apply(p, a, b), y) < M.ece(p, y)


def test_bootstrap_is_paired_and_reproducible():
    x = np.arange(50, dtype=float)
    lo, hi = M.bootstrap(lambda a, b: float(np.mean(a - b)), x, x)
    assert lo == hi == 0.0  # the same rows are drawn for both arrays
    assert M.bootstrap(np.mean, x) == M.bootstrap(np.mean, x)
    assert all(math.isnan(v) for v in M.bootstrap(np.mean, np.array([])))


# ------------------------------------------------------------------------------------- records
def test_loading_partial_state(run):
    R = S.Records([str(run)])
    assert len(R.exp("E1")) == 6 and len(R.exp("E2")) == 5  # torn line and the 429 are not ok records
    assert len(R.all["E2"]) == 6
    assert R.limits[0]["value"] == 500


def test_p1_mapping_orders_and_scale(run):
    R = S.Records([str(run)])
    d, f = S.pairs(R.exp("E1")), S.pairs(R.exp("E2"))
    assert d["p1"]["p"] == {"12": 0.8, "21": pytest.approx(0.7)}  # order 21 uses 1 - p_a
    assert f["p1"]["p"] == {"12": 0.9, "21": pytest.approx(0.8)}  # FL p_a is 0-100
    assert d["p3"]["p"]["12"] == 0.99 and d["p3"]["p"]["21"] == pytest.approx(0.01)  # clipped
    assert f["p3"]["p"] == {"12": 0.99, "21": 0.99}
    assert "p2" in f and "p2" not in S.complete(f)


def test_flip_and_headline_on_common_pairs(run):
    R = S.Records([str(run)])
    header, rows = S.headline(R)
    by = {r[0]: dict(zip(header, r)) for r in rows}
    assert by["D1"]["pairs"] == by["FL"]["pairs"] == 2  # p2 has one FL order only
    # D1 p3: 0.995 in both orders picks A both times, so response 1 then response 2: a flip
    assert by["D1"]["flip_rate"] == 0.5 and by["FL"]["flip_rate"] == 0.0  # FL picks response 1 both times on each
    # D1 averaged: p1 (0.8+0.7)/2 = 0.75 with y=1; p3 (0.99+0.01)/2 = 0.5 with y=0 -> half right
    assert by["D1"]["accuracy"] == 0.75 and by["D1"]["no_preference"] == 1
    assert by["D1"]["brier"] == pytest.approx(((0.75 - 1) ** 2 + 0.25) / 2, abs=1e-4)


def test_paired_table_has_cis(run):
    header, rows = S.paired(S.Records([str(run)]))
    assert [r[0] for r in rows][-1] == "flip_rate" and all(r[1] == 2 for r in rows)
    acc = dict(zip(header, rows[0]))
    assert acc["d1_minus_fl"] == pytest.approx(acc["d1"] - acc["fl"], abs=1e-4)


def test_e5_bitwise(tmp_path):
    r = tmp_path / "raw" / "t"
    base = {"A": 0.6123456789012345, "B": 0.3876543210987655}
    near = {"A": 0.6123456789012346, "B": 0.3876543210987654}
    write(r, "E1", [d1("p1", "12", 0, probs=base), d1("p2", "12", 0, probs=base)])
    write(r, "E5", [d1("p1", "12", 0, cond="a", exp="E5", probs=base), d1("p2", "12", 0, cond="a", exp="E5", probs=base),
                    d1("p1", "12", 0, cond="a2", exp="E5", probs=base), d1("p2", "12", 0, cond="a2", exp="E5", probs=base),
                    d1("p1", "12", 0, cond="d", exp="E5", probs=base),
                    d1("p2", "12", 0, cond="d", exp="E5", probs=near)])  # fmt: skip
    header, rows = S.e5_independence(S.Records([str(r)]))
    by = {row[0]: dict(zip(header, row)) for row in rows}
    assert by["a"]["pairs"] == 2
    assert by["a2"]["bitwise_same_as_alone"] == 2 and by["g"]["bitwise_same_as_alone"] == 2
    assert by["d"]["bitwise_same_as_alone"] == 1 and by["d"]["choice_changed"] == 0
    assert float(by["d"]["max_abs_diff_p_a"]) == pytest.approx(1.1e-16, rel=0.1)
    assert by["c"]["pairs"] == 0 and by["c"]["bitwise_same_as_alone"] == ""


def test_cost_and_throughput(run):
    R = S.Records([str(run)])
    header, rows = S.e7_cost(R)
    by = {r[0]: dict(zip(header, r)) for r in rows}
    assert float(by["D1"]["usd_per_call"]) == pytest.approx(1000 * 0.10 / 1e6)
    assert float(by["FL"]["usd_per_call"]) == pytest.approx((1000 * 0.30 + 20 * 2.50) / 1e6)
    assert by["D1"]["fl_over_d1_median_per_pair"] == 3.5
    header, rows = S.e7_throughput(R)
    by = {r[0]: dict(zip(header, r)) for r in rows}
    assert by["D1"]["binding_limit"] == "RPD" and by["D1"]["pairs_per_day_both_orders"] == 5000
    assert by["FL"]["requests_per_day"] == 500 and by["FL"]["pairs_per_day_both_orders"] == 250


def test_e8_repeat_noise(tmp_path):
    r = tmp_path / "raw" / "t"
    write(r, "E2", [fl("p1", "12", 90), fl("p1", "21", 20), fl("p2", "12", 60, label=0), fl("p2", "21", 70, label=0)])
    write(r, "E8", [fl("p1", "12", 80, exp="E8", sample=2), fl("p1", "21", 20, exp="E8", sample=2),
                    fl("p2", "12", 40, exp="E8", sample=2), fl("p2", "21", 70, exp="E8", sample=2)])
    header, rows = S.e8_repeat(S.Records([str(r)]))
    row = dict(zip(header, rows[0]))
    assert row["calls"] == 4 and row["verdict_changed"] == 0.25
    assert row["mean_abs_p_a_change"] == pytest.approx(0.075) and row["same_text"] == 0.5
    assert row["fl_flip_rate_same_pairs"] == 0.5  # p2 picks A in both orders


def test_main_writes_tsvs_and_docs(run, tmp_path, monkeypatch):
    res, doc = tmp_path / "results", tmp_path / "results.md"
    doc.write_text("x\n<!-- AUTO:headline -->\nold\n<!-- /AUTO:headline -->\n"
                   "<!-- AUTO:e4_headline -->\n<!-- /AUTO:e4_headline -->\ny\n")
    monkeypatch.setattr(S, "RES", str(res))
    monkeypatch.setattr(S, "DOCS", [str(doc)])
    monkeypatch.setattr(S, "LENGTHS", lambda: {})
    S.main([str(run)])
    assert (res / "headline.tsv").read_text().startswith("judge\tpairs\t")
    text = doc.read_text()
    assert "old" not in text and "| D1 | 2 |" in text and text.startswith("x\n") and text.endswith("y\n")
    assert "<!-- AUTO:e4_headline -->\n(no rows)\n" in text  # no E4 records yet
    S.main([str(run)])
    assert doc.read_text() == text  # idempotent


def test_empty_run_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "RES", str(tmp_path / "results"))
    monkeypatch.setattr(S, "DOCS", [])
    monkeypatch.setattr(S, "LENGTHS", lambda: {})
    tables = S.main([str(tmp_path / "nothing")])
    assert tables["headline"][1] == [] and tables["e7_cost"][1] == []
