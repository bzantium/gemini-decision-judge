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
TITLE = "A Steadier Judge, Not a Better One: Gemini Decision 1 on Human Preference Pairs"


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
    xs = np.linspace(26, 150, 160)
    t = (xs - xs[0]) / (xs[-1] - xs[0])
    for k in range(180):
        end = rng.uniform(-6, 96)
        ys = 45 + (end - 45) * t ** 1.6
        ax.plot(xs, ys, color=s.line, lw=0.7, alpha=0.9, zorder=2)
    ax.plot([26, 118], [45, 45], color=s.accent, lw=3, zorder=5, solid_capstyle="round")
    for r, a in ((2.6, 1.0),):
        ax.add_patch(Circle((118, 45), r, color=s.accent, lw=0, zorder=6, alpha=a))
    pk.cover_label(ax, s, 118, 38, "pref_choice", ha="center", size=11, color=s.ink)
    pk.cover_message(ax, s, 10, 80, "beside 999 other questions,\nthe same answer to the last bit")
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


if __name__ == "__main__":
    fns = (candidate_ruler, candidate_fanout, candidate_fields)
    paths = [pk.save_cover(f(), os.path.join(FIG, f"cover_{f.__name__.removeprefix('candidate_')}.png"))
             for f in fns]  # fmt: skip
    print("wrote", pk.contact_sheet(paths, os.path.join(FIG, "covers.png"), title=TITLE))
