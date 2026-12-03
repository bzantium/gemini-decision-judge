"""Figures from results/*.tsv with plotkit: name.png and name-dark.png in docs/figures/.

    uv run python analysis/plots.py          # after analysis/summary.py
"""
import csv
import os

import plotkit as pk
from matplotlib.patches import Rectangle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "docs", "figures")
NAMES = {"D1": "Decision 1", "FL": "Flash-Lite (verbalized)"}


def tsv(name):
    with open(os.path.join(ROOT, "results", f"{name}.tsv")) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _headline():
    return {r["judge"]: r for r in tsv("headline")}


def _lean(h):
    """'under' if the judge's mean confidence is below its accuracy, else 'over'."""
    return "under" if float(h["mean_confidence"]) < float(h["accuracy"]) else "over"


def reliability(size="blog"):
    """Two panels: observed share vs mean predicted P(response 1 better) per bin, with bin counts."""
    rows = tsv("reliability")
    head = _headline()
    t = pk.current()
    n = head["D1"]["pairs"]
    title = ("A tie on calibration error, leaning opposite ways" if _lean(head["D1"]) != _lean(head["FL"])
             else f"A tie on calibration error, both {_lean(head['D1'])}confident")  # fmt: skip
    fig, axes = pk.figure(
        size, ncols=2, height=7.2, title=title,
        subtitle=(f"Human share for response 1 by the judge's P(response 1 better), both orders averaged; "
                  f"{int(n):,} pairs, 15 bins"),
        note="Numbers next to the points are pairs per bin. Source: results/reliability.tsv", wspace=0.18,
    )  # fmt: skip
    for ax, (judge, color) in zip(axes, (("D1", t.blue), ("FL", t.orange))):
        pk.style_axes(ax, "Humans preferred response 1" if judge == "D1" else None,
                      "Judge's P(response 1 better)", grid="both", yfmt="{:.1f}", xfmt="{:.1f}")  # fmt: skip
        ax.set_xlim(0, 1)
        ax.set_ylim(-0.04, 1.06)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
        ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:g}")
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
        ax.plot([0, 1], [0, 1], color=t.gray, lw=pk.fs(1.2), ls=(0, (4, 3)), zorder=2)
        pk.panel_title(ax, f"{NAMES[judge]}   ECE {float(head[judge]['ece_15']):.3f}, {_lean(head[judge])}confident")
        bins = [r for r in rows if r["judge"] == judge and int(r["n"]) > 0]
        xs = [float(r["mean_p"]) for r in bins]
        ys = [float(r["observed"]) for r in bins]
        pk.line(ax, xs, ys, color)
        for x, y, r in zip(xs, ys, bins):
            above = y > x  # put the count on the side away from the diagonal
            pk.value_label(ax, r["n"], (x, y), 0, 7 if above else -7, va="bottom" if above else "top",
                           size=7, color=t.ink2)  # fmt: skip
    axes[1].text(0.97, 1.0, "calibrated", ha="right", va="bottom", fontsize=pk.fs(7.5), color=t.ink2)
    return fig


def alt_reliability():
    h = _headline()
    d, f = h["D1"], h["FL"]
    return (f"Reliability diagrams on {int(d['pairs']):,} HelpSteer3 pairs. Decision 1's points lie "
            f"{'on a steeper line than' if _lean(d) == 'under' else 'on a flatter line than'} the diagonal: mean confidence {float(d['mean_confidence']):.2f} "
            f"against accuracy {float(d['accuracy']):.2f}, ECE {float(d['ece_15']):.3f}. Flash-Lite piles its "
            f"probabilities at the extremes: mean confidence {float(f['mean_confidence']):.2f} against accuracy "
            f"{float(f['accuracy']):.2f}, ECE {float(f['ece_15']):.3f}.")


def _order_swap():
    return {r["judge"]: r for r in tsv("order_swap")}


def order_swap(size="blog"):
    """Two panels: pairs per cell of (P with response 1 first, P with it second); flip quadrants tinted."""
    grid = tsv("order_grid")
    sw = _order_swap()
    t = pk.current()
    n = int(sw["D1"]["pairs"])
    fig, axes = pk.figure(
        size, ncols=2, height=6.0,
        title="Flash-Lite's reversals are confident; Decision 1's stay near 0.5",
        subtitle=(f"P(response 1 better) with response 1 shown first vs shown second; dot area is pairs "
                  f"per cell; {n:,} pairs, 10 x 10 cells"),
        note="Shaded: the picked response changes with the order. End to end: at most 0.2 in one order, at least 0.8 in the other. Source: results/order_grid.tsv", wspace=0.18,
    )  # fmt: skip
    peak = max(int(r["n"]) for r in grid)
    for ax, (judge, color) in zip(axes, (("D1", t.blue), ("FL", t.orange))):
        pk.style_axes(ax, "Response 1 shown second" if judge == "D1" else None, "Response 1 shown first",
                      grid="both")  # fmt: skip
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xticks([0, 0.5, 1])
        ax.set_yticks([0, 0.5, 1])
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:g}")
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
        for x0, y0 in ((0, 0.5), (0.5, 0)):
            ax.add_patch(Rectangle((x0, y0), 0.5, 0.5, color=t.grid, lw=0, zorder=0))
        ax.plot([0, 1], [0, 1], color=t.gray, lw=pk.fs(1.2), ls=(0, (4, 3)), zorder=1)
        cells = [r for r in grid if r["judge"] == judge]
        xs = [float(r["lo_12"]) + 0.05 for r in cells]
        ys = [float(r["lo_21"]) + 0.05 for r in cells]
        ss = [pk.fs(900) * int(r["n"]) / peak for r in cells]
        ax.scatter(xs, ys, s=ss, color=color, alpha=0.85, lw=0, zorder=3)
        r = sw[judge]
        pk.panel_title(ax, f"{NAMES[judge].split(' (')[0]}   flips {float(r['flip_rate']) * 100:.1f}%, "
                           f"{int(r['end_to_end'])} end to end")  # fmt: skip
    return fig


def alt_order_swap():
    sw = _order_swap()
    d, f = sw["D1"], sw["FL"]
    return (f"For each of {int(d['pairs']):,} HelpSteer3 pairs, the judge's probability with response 1 shown "
            f"first against shown second. Decision 1's dots stay on a band along the diagonal: it flips on "
            f"{float(d['flip_rate']) * 100:.1f}% of pairs, never by 0.5 or more. Flash-Lite's sit in the corners, and "
            f"{int(f['end_to_end'])} pairs jump from one end to the other: 0.2 or less in one order and 0.8 or more in "
            f"the other; it flips on {float(f['flip_rate']) * 100:.1f}%.")


if __name__ == "__main__":
    r = pk.render_both(reliability, "reliability", FIG, alt=alt_reliability())
    print(r.picture("docs/figures/"))
    r = pk.render_both(order_swap, "order_swap", FIG, alt=alt_order_swap())
    print(r.picture("docs/figures/"))
