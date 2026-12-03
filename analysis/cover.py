"""The post's cover (one 1600 x 900 PNG), three candidates and a contact sheet. No title on the
cover (it is printed next to it); one message line with the finding the title doesn't say.
Drawn from results/*.tsv, so every drawn proportion is a measured one.

    uv run python analysis/cover.py      # docs/figures/cover_<name>.png and docs/figures/covers.png
"""
import csv
import os

import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch

import plotkit as pk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "docs", "figures")
TITLE = "A Steadier, Cheaper Judge: Gemini Decision 1 on Human Preference Pairs"


def tsv(name):
    with open(os.path.join(ROOT, "results", f"{name}.tsv")) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _cost():
    return {r["judge"]: float(r["usd_per_1000_pairs"]) for r in tsv("e7_cost")}


def candidate_ruler():
    """Two bars at true scale on one dollar ruler: the price of 1,000 pairs judged in both orders."""
    c = _cost()
    fig, ax, s = pk.cover_canvas("paper")
    x0, unit = 12, 128 / 1.2  # the ruler runs $0 .. $1.20
    ax.plot([x0, x0 + 1.2 * unit], [22, 22], color=s.ink, lw=1.2, zorder=3)
    for k in range(25):
        v = k * 0.05
        h = 4 if k % 4 == 0 else (2.5 if k % 2 == 0 else 1.5)
        ax.plot([x0 + v * unit] * 2, [22, 22 + h], color=s.ink, lw=1, zorder=3)
        if k % 4 == 0:
            pk.cover_label(ax, s, x0 + v * unit, 16, f"${v:.2f}", size=10, ha="center", color=s.ink)
    for y, judge, col, name in ((56, "FL", s.ink2, "Flash-Lite"), (36, "D1", s.accent, "Decision 1")):
        ax.add_patch(FancyBboxPatch((x0, y), c[judge] * unit, 10, boxstyle="round,pad=0,rounding_size=1.5",
                                    facecolor=col, lw=0, zorder=2))  # fmt: skip
        pk.cover_label(ax, s, x0, y + 14, f"{name}  ${c[judge]:.2f}", size=12, color=s.ink)
    pk.cover_message(ax, s, 148, 80, "1,000 pairs, both orders:\na third of the price", ha="right")
    return fig


def candidate_fanout():
    """One input fans out to 1,000 questions; the judging question runs straight through and lands
    on the same point every time (bitwise the same alone or beside 999 others)."""
    fig, ax, s = pk.cover_canvas("night", glow=(118, 45))
    rng = np.random.default_rng(3)
    ax.add_patch(FancyBboxPatch((10, 33), 16, 24, boxstyle="round,pad=0,rounding_size=1.5",
                                facecolor="none", edgecolor=s.ink2, lw=1.4, zorder=4))  # fmt: skip
    for i in range(5):
        ax.plot([13, 23 - 3 * (i % 2)], [52 - i * 3.6] * 2, color=s.ink2, lw=1.2, zorder=4)
    pk.cover_label(ax, s, 18, 29, "one pair", ha="center", size=10)
    xs = np.linspace(26, 166, 180)
    t = (xs - xs[0]) / (xs[-1] - xs[0])
    for k in range(180):
        end = rng.uniform(-6, 96)
        ys = 45 + (end - 45) * t ** 1.6
        ax.plot(xs, ys, color=s.line, lw=0.7, alpha=0.9, zorder=2)
    ax.plot([26, 118], [45, 45], color=s.accent, lw=3, zorder=5, solid_capstyle="round")
    for r, a in ((2.6, 1.0),):
        ax.add_patch(Circle((118, 45), r, color=s.accent, lw=0, zorder=6, alpha=a))
    pk.cover_label(ax, s, 118, 38, "pref_choice", ha="center", size=11, color=s.ink)
    pk.cover_message(ax, s, 10, 74, "beside 999 other questions,\nthe same answer to the last bit")
    return fig


def candidate_fields():
    """The order-swap grid of both judges as two dot fields: Decision 1 on a band along the
    diagonal, Flash-Lite in the corners (results/order_grid.tsv, real counts)."""
    grid = tsv("order_grid")
    fig, ax, s = pk.cover_canvas("ink")
    peak = max(int(r["n"]) for r in grid)
    side, y0 = 56, 14
    for judge, x0, col in (("D1", 18, s.accent), ("FL", 86, s.ink2)):
        ax.plot([x0, x0 + side], [y0, y0 + side], color=s.line, lw=1, ls=(0, (3, 2)), zorder=1)
        ax.add_patch(FancyBboxPatch((x0, y0), side, side, boxstyle="round,pad=0,rounding_size=1",
                                    facecolor="none", edgecolor=s.line, lw=1, zorder=1))  # fmt: skip
        for r in grid:
            if r["judge"] != judge:
                continue
            cx = x0 + (int(r["bin_12"]) + 0.5) * side / 10
            cy = y0 + (int(r["bin_21"]) + 0.5) * side / 10
            rad = 2.9 * (int(r["n"]) / peak) ** 0.5
            ax.add_patch(Circle((cx, cy), max(rad, 0.35), color=col, lw=0, zorder=3))
        pk.cover_label(ax, s, x0, y0 - 5, "Decision 1" if judge == "D1" else "Flash-Lite", size=11,
                       color=s.ink)  # fmt: skip
    pk.cover_message(ax, s, 10, 80, "swap the two responses: who holds")
    return fig


# ---- round 2 (author: show the judge's advantage: holds under a swap, same accuracy, a third of
# the price). Real values only: one real pair for the dials, real counts for the fields.
EXAMPLE_PAIR = "hs3-0031"  # FL: P(response 1 better) 0.01 in one order, 0.99 in the other; D1 0.795 / 0.822


def _pair_probs(pid):
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import summary as S
    R = S.Records([os.path.join(ROOT, "results", "raw", "free-2026-12-03")])
    d1, fl, _ = S._judges(R)
    return {"FL": (fl[pid]["p"]["12"], fl[pid]["p"]["21"]), "D1": (d1[pid]["p"]["12"], d1[pid]["p"]["21"])}


def _dial(ax, s, cx, cy, r, ps, color, label, ghost_ls=(0, (2.2, 1.6))):
    """A half-circle gauge for P(response 1 better), 0 on the left, 1 on the right, with one
    needle per order (solid: response 1 shown first; dotted: swapped)."""
    from matplotlib.patches import Arc, Wedge
    ax.add_patch(Arc((cx, cy), 2 * r, 2 * r, theta1=0, theta2=180, color=s.ink2, lw=2.2, zorder=2))
    for k in range(11):
        a = np.pi * (1 - k / 10)
        t = 0.9 if k % 5 else 0.84
        ax.plot([cx + r * t * np.cos(a), cx + r * np.cos(a)], [cy + r * t * np.sin(a), cy + r * np.sin(a)],
                color=s.ink2, lw=1.4 if k % 5 == 0 else 0.9, zorder=2)
    a0, a1 = sorted(180 * (1 - p) for p in ps)
    ax.add_patch(Wedge((cx, cy), r * 0.8, a0, a1, width=r * 0.8, facecolor=color, alpha=0.16, lw=0, zorder=1))
    for p, ls in zip(ps, ("-", ghost_ls)):
        a = np.pi * (1 - p)
        ax.plot([cx, cx + r * 0.78 * np.cos(a)], [cy, cy + r * 0.78 * np.sin(a)], color=color, lw=4,
                ls=ls, solid_capstyle="round", dash_capstyle="round", zorder=4)
    ax.add_patch(Circle((cx, cy), 1.6, color=s.ink, lw=0, zorder=5))
    pk.cover_label(ax, s, cx, cy - 6, label, size=14, ha="center", color=s.ink)


def candidate_dials():
    """(A) One real pair, asked in both orders. The prompted judge's needle swings from one end to
    the other; Decision 1's two needles sit almost on top of each other."""
    ps = _pair_probs(EXAMPLE_PAIR)
    sw = {r["judge"]: r for r in tsv("order_swap")}
    fig, ax, s = pk.cover_canvas("paper")
    _dial(ax, s, 44, 21, 30, ps["FL"], s.accent, "prompted Flash-Lite")
    _dial(ax, s, 116, 21, 30, ps["D1"], s.accent2, "Decision 1")
    assert int(sw["D1"]["end_to_end"]) == 0 < int(sw["FL"]["end_to_end"])
    # which needle is which: solid = response 1 shown first (as A), dotted = shown second (as B)
    pk.cover_label(ax, s, 22, 25.5, "A first", size=11, color=s.ink)
    pk.cover_label(ax, s, 66, 25.5, "B first", size=11, color=s.ink, ha="right")
    a_mid = np.pi * (1 - sum(ps["D1"]) / 2)
    pk.cover_label(ax, s, 116 + 30 * 0.5 * np.cos(a_mid), 21 + 30 * 0.5 * np.sin(a_mid) + 4.5,
                   "A first, B first", size=11, color=s.ink, ha="right")  # fmt: skip
    pk.cover_message(ax, s, 80, 75, "swap the order: one judge flips with confidence,\nthe other barely moves",
                     ha="center")  # fmt: skip
    return fig


def candidate_coins():
    """(B) The price of 1,000 pairs in both orders as stacks of 10-cent coins at true count."""
    c = _cost()
    h = {r["judge"]: float(r["accuracy"]) for r in tsv("headline")}
    fig, ax, s = pk.cover_canvas("mint")
    w, t = 22, 3.4  # coin width and thickness, in units
    for cx, judge, col, name in ((62, "FL", s.ink2, "prompted Flash-Lite"), (122, "D1", s.accent, "Decision 1")):
        n = round(c[judge] / 0.10)
        for i in range(n):
            y = 16 + i * t
            ax.add_patch(FancyBboxPatch((cx - w / 2, y), w, t - 0.6, boxstyle="round,pad=0,rounding_size=1.2",
                                        facecolor=pk.shade(col, 0.15 if i % 2 else 0), lw=0, zorder=3))  # fmt: skip
        ax.plot([cx - w / 2 - 4, cx + w / 2 + 4], [15.4, 15.4], color=s.ink2, lw=1.2, zorder=2)
        pk.cover_label(ax, s, cx, 10, f"{name}  ${c[judge]:.2f}", size=13, ha="center", color=s.ink)
    assert abs(h["D1"] - h["FL"]) < 0.02
    pk.cover_message(ax, s, 10, 74, "same accuracy,\na third of the price")
    return fig


def candidate_split_fields():
    """(C) 1,000 swapped pairs per judge, one tile each, in pair order. Lit tiles: the judge says
    0.2 or less in one order and 0.8 or more in the other (results/order_swap.tsv)."""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import summary as S
    R = S.Records([os.path.join(ROOT, "results", "raw", "free-2026-12-03")])
    d1, fl, common = S._judges(R)

    def ends(prs):
        return [(lambda a, b: (a <= 0.2 and b >= 0.8) or (a >= 0.8 and b <= 0.2))(prs[i]["p"]["12"], prs[i]["p"]["21"])
                for i in common]  # fmt: skip

    fig, ax, s = pk.cover_canvas("paper")
    cols, rows, c = 40, 25, 1.55
    for x0, flags, col, name in ((10, ends(fl), s.accent, "prompted Flash-Lite"), (88, ends(d1), s.accent2, "Decision 1")):
        y0 = 18
        for k, on in enumerate(flags):
            i, j = k % cols, k // cols
            ax.add_patch(FancyBboxPatch((x0 + i * c + 0.25, y0 + (rows - 1 - j) * c + 0.25), c - 0.5, c - 0.5,
                                        boxstyle="round,pad=0,rounding_size=0.3",
                                        facecolor=col if on else s.line, lw=0, zorder=2))  # fmt: skip
        pk.cover_label(ax, s, x0, y0 - 5, f"{name}  {sum(flags)}", size=13, color=s.ink)
    pk.cover_message(ax, s, 10, 74, "1,000 pairs, swapped:\nwho reverses with confidence")
    return fig


if __name__ == "__main__":
    fns = (candidate_ruler, candidate_fanout, candidate_fields)
    paths = [pk.save_cover(f(), os.path.join(FIG, f"cover_{f.__name__.removeprefix('candidate_')}.png"))
             for f in fns]  # fmt: skip
    print("wrote", pk.contact_sheet(paths, os.path.join(FIG, "covers.png"), title=TITLE))
    fns2 = (candidate_dials, candidate_coins, candidate_split_fields)
    paths2 = [pk.save_cover(f(), os.path.join(FIG, f"cover_{f.__name__.removeprefix('candidate_')}.png"))
              for f in fns2]  # fmt: skip
    print("wrote", pk.contact_sheet(paths2, os.path.join(FIG, "covers_v2.png"), title=TITLE))
