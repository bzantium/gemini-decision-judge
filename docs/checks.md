# Checks

Repo-only checks that make the post's comparison fair. Each reaches the post as at most one
sentence (two or three in total) in its "How it was measured" note, which links this file. Results are filled from
`docs/results.md` tables once the runs are done; plan rows marked `repo` in `docs/plan.md`.

## FL repeat noise (E8)

Does Flash-Lite's verdict change on a plain repeat of the same request? Its flip rate on order
swap (H3) is read against this rate. 100 pairs, both orders, one repeat. Result: pending.

## FL sampled confidence (E3)

Is Flash-Lite only behind on calibration because a verbalized probability is a weak method? Share
of 5 samples for A on 100 pairs (first order), paired Brier against Decision 1 on the same pairs.
Result: pending.

## Expert votes that disagree (E4)

HelpSteer3's labels are consensus-filtered. Do the calibration and accuracy comparisons hold on
400 MT-Bench expert-judged items, where votes can disagree (single-judge share reported)? Result:
pending.

## Single order, ranking, recalibration, latency (E12)

From the E1/E2 records, no extra calls: single-order accuracy, Brier and ECE (one random order
per pair, and each order alone); log loss; AUROC; ECE and Brier after a Platt fit on a random 50%
split; Flash-Lite's `p_a`/`better` conflicts; per-call latency, client and `server-timing`.
Result: pending.
