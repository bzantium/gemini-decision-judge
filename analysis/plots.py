"""Figures from results/*.tsv with plotkit: name.png and name-dark.png in docs/figures/.

    uv run python analysis/plots.py          # after analysis/summary.py
"""
import csv
import os

import plotkit as pk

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
    title = (f"Decision 1 is {_lean(head['D1'])}confident, Flash-Lite {_lean(head['FL'])}confident"
             if _lean(head["D1"]) != _lean(head["FL"]) else
             f"Both judges are {_lean(head['D1'])}confident")  # fmt: skip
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
        pk.panel_title(ax, f"{NAMES[judge]}   ECE {float(head[judge]['ece_15']):.3f}")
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


if __name__ == "__main__":
    r = pk.render_both(reliability, "reliability", FIG, alt=alt_reliability())
    print(r.picture("docs/figures/"))
