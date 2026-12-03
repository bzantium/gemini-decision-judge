# TITLE: WHAT, ON WHAT

TWO OR THREE SENTENCES: what was done, the headline result in plain words, and the post
("The story is in [the blog post](https://bzantium.github.io/posts/gemini-decision-judge/)."). What this repo is not,
if a reader might expect a library.

## Results at a glance

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/figures/example-dark.png"><img alt="ONE SENTENCE WITH THE KEY NUMBERS." src="docs/figures/example.png"></picture>

WHAT IS PLOTTED, ON WHAT HARDWARE.

| CASE | METRIC | ... |
|---|---:|---:|

How the numbers were taken, in one sentence. Every number, with the run it came from, is in
[docs/results.md](docs/results.md).

## Reproduce

HARDWARE AND RUNTIME NEEDED.

```bash
git clone https://github.com/bzantium/gemini-decision-judge && cd gemini-decision-judge
uv sync                                        # https://docs.astral.sh/uv/ ; workloads may need more (docs/guide.md)
RUN_TAG=HARDWARE-DATE bash scripts/run_all.sh   # writes results/raw/$RUN_TAG and the tables
bash scripts/summarize.sh $RUN_TAG              # tables and figures from the records, no API calls
```

## Known issues

See [docs/known_issues.md](docs/known_issues.md).

## Acknowledgments

PROGRAM AND CREDITS IN ONE OR TWO SENTENCES; PROJECTS THIS BUILDS ON; UPSTREAM PRS.

## References

- [The blog post](https://bzantium.github.io/posts/gemini-decision-judge/)
- MAIN LIBRARIES AND THEIR DOCS; MODELS AND DATASETS (NOT IN THIS REPO, OWN LICENSES).

## License

MIT
