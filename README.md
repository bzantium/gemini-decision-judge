# Gemini Decision 1 as a pairwise judge, on human preference labels

Gemini Decision 1 (the Decisions API) and a prompted Gemini 3.5 Flash-Lite judged the same 1,000
HelpSteer3 preference pairs, each in both orders. Decision 1 is as accurate and as well calibrated
as Flash-Lite, flips less often when the two responses swap places, returns bitwise identical
answers on a repeat and beside up to 999 other questions, and costs about 3.3x less per verdict.
The story is in [the blog post](https://bzantium.github.io/posts/gemini-decision-judge/). This
repo holds the runner, every request's record and the analysis; it is not a library.

## Results at a glance

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/figures/order_swap-dark.png"><img alt="For each of 1,000 HelpSteer3 pairs, the judge's probability with response 1 shown first against shown second. Decision 1's dots stay on a band along the diagonal: it flips on 13.2% of pairs, never by 0.5 or more. Flash-Lite's sit in the corners, and 89 pairs jump from one end to the other: 0.2 or less in one order and 0.8 or more in the other; it flips on 18.3%." src="docs/figures/order_swap.png"></picture>

Each pair's P(response 1 better) with response 1 shown first against shown second, 1,000
HelpSteer3 validation pairs.

| judge | accuracy | Brier | flips on order swap | $ per 1,000 pairs, both orders |
|---|---:|---:|---:|---:|
| Decision 1 | **0.786** | **0.152** | **13.2%** | **0.31** |
| Flash-Lite (verbalized `p_a`) | 0.778 | 0.156 | 18.3% | 1.01 |

Probabilities are averaged over both orders and clipped to [0.01, 0.99]; accuracy and Brier are a
tie (paired bootstrap intervals of the differences contain zero), the flip-rate difference is not.
Every number, with the run it came from, is in [docs/results.md](docs/results.md); the repo-only
checks (Flash-Lite repeat noise, MT-Bench expert votes, single order, Platt fit, latency) are in
[docs/checks.md](docs/checks.md).

## Reproduce

A CPU machine and a Gemini API key (`GEMINI_API_KEY`). Decision 1 fits in its free tier (10,000
requests a day); Flash-Lite's free tier stopped at 500 requests a day, so a full run on it takes
several days or a paid tier (the original run linked billing partway, `docs/journal.md`). Only
public CC-BY data is sent (HelpSteer3, MT-Bench human judgments) plus synthetic filler questions.
A new run needs the two dataset files in `.cache/data/` first; `docs/notes.md` ("Data samples")
gives their sources, paths and sha256. Rebuilding the tables from the committed records needs
neither data nor a key.

```bash
git clone https://github.com/bzantium/gemini-decision-judge && cd gemini-decision-judge
source scripts/env.sh && uv sync               # https://docs.astral.sh/uv/ ; caches stay in .cache/
RUN_TAG=free-$(date +%F) bash scripts/run_all.sh   # every experiment; writes results/raw/$RUN_TAG
bash scripts/summarize.sh free-2026-12-03      # tables and figures from the committed records, no API calls
```

`scripts/summarize.sh` alone rebuilds every table in `results/*.tsv`, the AUTO blocks in
`docs/results.md` and `docs/checks.md`, and the figures, from the records in
`results/raw/free-2026-12-03/`. `analysis/cover.py` draws the post's cover candidates.

## Known issues

See [docs/known_issues.md](docs/known_issues.md).

## References

- [The blog post](https://bzantium.github.io/posts/gemini-decision-judge/)
- [Decisions API guide](https://aistudio.google.com/docs/decisions-api),
  [google-genai](https://pypi.org/project/google-genai/) 3.6.1,
  [plotkit](https://github.com/bzantium/plotkit) for the figures
- [HelpSteer3-Preference](https://huggingface.co/datasets/nvidia/HelpSteer3) (CC-BY-4.0) and
  [MT-Bench human judgments](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments)
  (CC-BY-4.0); not in this repo, under their own licenses

## License

MIT
