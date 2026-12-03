"""Figures from results/*.tsv with plotkit: name.png and name-dark.png in docs/figures/.

    uv run python analysis/plots.py          # after analysis/summary.py
"""
import csv
import os

import plotkit as pk
from matplotlib.patches import Rectangle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "docs", "figures")
NAMES = {"D1": "Decision 1", "FL": "Flash-Lite (prompted)"}


def tsv(name):
    with open(os.path.join(ROOT, "results", f"{name}.tsv")) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _headline():
    return {r["judge"]: r for r in tsv("headline")}


def _lean(h):
    """'under' if the judge's mean confidence is below its accuracy, else 'over'."""
    return "under" if float(h["mean_confidence"]) < float(h["accuracy"]) else "over"


def _seg_dist(px, py, ax_, ay, bx, by):
    """Distance from (px, py) to the segment (ax_, ay)-(bx, by)."""
    dx, dy = bx - ax_, by - ay
    t = max(0.0, min(1.0, ((px - ax_) * dx + (py - ay) * dy) / ((dx * dx + dy * dy) or 1)))
    return ((px - ax_ - t * dx) ** 2 + (py - ay - t * dy) ** 2) ** 0.5


def reliability(size="blog"):
    """Two panels: observed share vs mean predicted P(response 1 better) per bin, with bin counts."""
    rows = tsv("reliability")
    head = _headline()
    t = pk.current()
    n = head["D1"]["pairs"]
    ece = next(r for r in tsv("paired") if r["metric"] == "ece_15")
    lo, hi = (float(v) for v in ece["diff_ci"].strip("[]").split(","))
    title = ("Calibration error: a tie within the intervals, leaning opposite ways"
             if _lean(head["D1"]) != _lean(head["FL"])
             else f"Calibration error: a tie within the intervals, both {_lean(head['D1'])}confident")  # fmt: skip
    fig, axes = pk.figure(
        size, ncols=2, height=7.2, title=title,
        subtitle=(f"Human share for response 1 by the judge's P(response 1 better), both orders averaged; "
                  f"{int(n):,} pairs, 15 bins"),
        note=(f"ECE difference, Decision 1 minus Flash-Lite: 95% interval [{lo:.3f}, {hi:.3f}]"
              f"{' includes zero' if lo <= 0 <= hi else ''}. Labels: pairs per bin. "
              "Source: results/reliability.tsv, paired.tsv"), wspace=0.18,
    )  # fmt: skip
    for ax, (judge, color) in zip(axes, (("D1", t.blue), ("FL", t.orange))):
        pk.style_axes(ax, "Humans preferred response 1" if judge == "D1" else None,
                      "Judge's P(response 1 better)", grid="both", yfmt="{:.1f}", xfmt="{:.1f}")  # fmt: skip
        ax.set_xlim(0, 1)
        ax.set_ylim(-0.04, 1.1)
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
        placed = []  # label centers already used, so later labels keep clear of them
        for k, (x, y, r) in enumerate(zip(xs, ys, bins)):
            # put the count where it is farthest from the curve, the diagonal, the points and the
            # labels placed so far
            best, pos = -1.0, None
            for dx, dy, ha, va in ((0, 9, "center", "bottom"), (0, -9, "center", "top"),
                                   (-9, 0, "right", "center"), (9, 0, "left", "center"),
                                   (-7, 7, "right", "bottom"), (7, 7, "left", "bottom"),
                                   (-7, -7, "right", "top"), (7, -7, "left", "top")):
                # approximate label center in data units (about 200 points per axis unit)
                lx = x + (dx + (8 if ha == "left" else -8 if ha == "right" else 0)) / 200
                ly = y + (dy + (4 if va == "bottom" else -4 if va == "top" else 0)) / 200
                segs = [(xs[j], ys[j], xs[j + 1], ys[j + 1]) for j in range(len(xs) - 1)] + [(0, 0, 1, 1)]
                gap = min([_seg_dist(lx, ly, *sg) for sg in segs] +
                          [((lx - u) ** 2 + (ly - v) ** 2) ** 0.5 for u, v in zip(xs, ys)] +
                          [0.5 * ((lx - u) ** 2 + (4 * (ly - v)) ** 2) ** 0.5 for u, v in placed])
                own = ((lx - x) ** 2 + (ly - y) ** 2) ** 0.5
                nearest_other = min([((lx - u) ** 2 + (ly - v) ** 2) ** 0.5
                                     for j, (u, v) in enumerate(zip(xs, ys)) if j != k] or [9])
                if own > 0.8 * nearest_other:  # the label must read as this point's
                    continue
                if 0.02 <= lx <= 0.99 and -0.02 <= ly <= 1.08 and gap > best:
                    best, pos = gap, (dx, dy, ha, va, lx, ly)
            dx, dy, ha, va, lx, ly = pos or (0, 9, "center", "bottom", x, y + 0.06)
            placed.append((lx, ly))
            pk.value_label(ax, r["n"], (x, y), dx, dy, va=va, ha=ha, size=7, color=t.ink2)  # fmt: skip
    axes[1].text(0.97, 1.0, "calibrated", ha="right", va="bottom", fontsize=pk.fs(7.5), color=t.ink2)
    return fig


def alt_reliability():
    h = _headline()
    d, f = h["D1"], h["FL"]
    return (f"Reliability diagrams on {int(d['pairs']):,} HelpSteer3 pairs. Decision 1's points lie "
            f"{'on a steeper line than' if _lean(d) == 'under' else 'on a flatter line than'} the diagonal: mean confidence {float(d['mean_confidence']):.2f} "
            f"against accuracy {float(d['accuracy']):.2f}, ECE {float(d['ece_15']):.3f}. Prompted Flash-Lite piles its "
            f"probabilities at the extremes: mean confidence {float(f['mean_confidence']):.2f} against accuracy "
            f"{float(f['accuracy']):.2f}, ECE {float(f['ece_15']):.3f}. The 95% interval of the ECE difference contains zero.")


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
        pk.panel_title(ax, f"{NAMES[judge]}   flips {float(r['flip_rate']) * 100:.1f}%, "
                           f"{int(r['end_to_end'])} end to end")  # fmt: skip
    return fig


def alt_order_swap():
    sw = _order_swap()
    d, f = sw["D1"], sw["FL"]
    return (f"For each of {int(d['pairs']):,} HelpSteer3 pairs, the judge's probability with response 1 shown "
            f"first against shown second. Decision 1's dots stay on a band along the diagonal: it flips on "
            f"{float(d['flip_rate']) * 100:.1f}% of pairs, never by 0.5 or more. Prompted Flash-Lite's sit in the corners, and "
            f"{int(f['end_to_end'])} pairs jump from one end to the other: 0.2 or less in one order and 0.8 or more in "
            f"the other; it flips on {float(f['flip_rate']) * 100:.1f}%.")


if __name__ == "__main__":
    r = pk.render_both(reliability, "reliability", FIG, alt=alt_reliability())
    print(r.picture("docs/figures/"))
    r = pk.render_both(order_swap, "order_swap", FIG, alt=alt_order_swap())
    print(r.picture("docs/figures/"))
