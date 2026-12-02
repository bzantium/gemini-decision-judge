"""The pairs both judges see: HelpSteer3 validation (HS3) and MT-Bench human judgments (MTB).

Samples are fixed by seed (docs/plan.md): 1,000 HS3 non-tie pairs drawn uniformly at random, 100
of those for E5/E8/E3 (the first 30 of them for E5(f)), 400 MTB majority items for E4. A pair is a
dict with ``pair_id``, ``context`` (list of {role, content}), ``r1``, ``r2``, ``label`` (1 if r1
is preferred by the human majority, 0 if r2) and ``domain``.

Order ``"12"`` puts r1 as Response A; ``"21"`` puts r2 as Response A.
"""
from __future__ import annotations

import ast
import collections
import gzip
import json
import random
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HS3_FILE = ROOT / ".cache/data/helpsteer3/preference_validation.jsonl.gz"
MTB_FILE = ROOT / ".cache/data/mtbench/human.parquet"

SEED = 20261203
N_HS3 = 1000
N_SUB = 100  # E5, E8, E3
N_BIG = 30  # E5(f)
N_MTB = 400
ORDERS = ("12", "21")


def _ctx(c):
    return ast.literal_eval(c) if isinstance(c, str) else list(c)


@lru_cache(maxsize=1)
def hs3_all() -> list[dict]:
    """Every non-tie HS3 validation pair (1,920), ids from the row index in the file."""
    out = []
    with gzip.open(HS3_FILE, "rt") as f:
        for i, line in enumerate(f):
            r = json.loads(line)
            pref = int(r["overall_preference"])
            if pref == 0:
                continue
            out.append({"pair_id": f"hs3-{i:04d}", "context": _ctx(r["context"]), "r1": r["response1"],
                        "r2": r["response2"], "label": 1 if pref < 0 else 0, "domain": r["domain"],
                        "overall_preference": pref})
    return out


@lru_cache(maxsize=1)
def hs3_sample() -> list[dict]:
    """The 1,000 pairs of E1 and E2, in a fixed random order, the 100 E5 pairs first so their
    first-order E1 calls (E5(g)) happen early and the 12 h gap to E5 starts early."""
    pairs = hs3_all()
    rng = random.Random(SEED)
    picked = rng.sample(range(len(pairs)), N_HS3)
    sample = [pairs[i] for i in picked]
    sub = set(p["pair_id"] for p in hs3_subset())
    return [p for p in sample if p["pair_id"] in sub] + [p for p in sample if p["pair_id"] not in sub]


@lru_cache(maxsize=1)
def hs3_subset() -> list[dict]:
    """The 100 pairs of E5, E8 and E3 (random, from the 1,000). E5(f) uses the first 30."""
    pairs = hs3_all()
    rng = random.Random(SEED)
    picked = rng.sample(range(len(pairs)), N_HS3)
    sub = random.Random(SEED + 1).sample(picked, N_SUB)
    return [pairs[i] for i in sub]


@lru_cache(maxsize=1)
def mtb_items() -> list[dict]:
    """MTB (question, model pair, turn) items with a majority: one model has more than half of
    all votes, tie votes counted. r1 is the alphabetically first model. Turn 2 items put the
    first user turn in the conversation and each model's first answer, the second user turn and
    its second answer in its response, so the request has the same three parts as HS3."""
    import pyarrow.parquet as pq

    rows = pq.read_table(MTB_FILE).to_pylist()
    groups = collections.defaultdict(list)
    for r in rows:
        m1, m2 = sorted((r["model_a"], r["model_b"]))
        conv = {r["model_a"]: r["conversation_a"], r["model_b"]: r["conversation_b"]}
        win = "tie" if r["winner"] == "tie" else (r["model_a"] if r["winner"] == "model_a" else r["model_b"])
        groups[(int(r["question_id"]), m1, m2, int(r["turn"]))].append((win, conv[m1], conv[m2]))
    items = []
    for (qid, m1, m2, turn), votes in sorted(groups.items()):
        c = collections.Counter(v[0] for v in votes)
        top, n = c.most_common(1)[0]
        if top == "tie" or n * 2 <= len(votes):
            continue
        c1, c2 = votes[0][1], votes[0][2]
        if turn == 1:
            context, r1, r2 = c1[:1], c1[1]["content"], c2[1]["content"]
        else:
            context = c1[:1]
            r1 = _turns(c1[1:4])
            r2 = _turns(c2[1:4])
        items.append({"pair_id": f"mtb-{qid}-{m1}-{m2}-t{turn}", "context": context, "r1": r1, "r2": r2,
                      "label": 1 if top == m1 else 0, "domain": "mtbench", "n_votes": len(votes),
                      "majority_share": n / len(votes),
                      "single_judge": len(votes) == 1})
    return items


def _turns(msgs) -> str:
    return "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in msgs)


@lru_cache(maxsize=1)
def mtb_sample() -> list[dict]:
    items = mtb_items()
    return random.Random(SEED + 2).sample(items, N_MTB)


def render(pair: dict, order: str) -> str:
    """The shared input both judges see (same layout as the probes)."""
    a, b = (pair["r1"], pair["r2"]) if order == "12" else (pair["r2"], pair["r1"])
    conv = "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in pair["context"])
    return f"## Conversation\n\n{conv}\n\n## Response A\n\n{a}\n\n## Response B\n\n{b}\n"
