# Journal

## Round 0: intake, 2026-12-03

- **Ran:** repo from the research-repo template (pipeline test: 3 passed); venv and caches under
  `.cache/` (`source scripts/env.sh`); `google-genai==3.6.1` (latest on PyPI, 2026-11-18) and
  `pyarrow` added. No prior post on the blog uses the Gemini API, so nothing to build on or repeat.
- **Compute:** 0 API calls.
- **Review:** none (intake).
- **Decisions:**
  - Public SDK and public docs only (Gemini API docs, changelog, Google blog 2026-11-11, codelab,
    API reference); request and response shapes checked against the installed SDK source.
  - Datasets: HelpSteer3-Preference validation (CC-BY-4.0, per-annotator strengths, four
    domains) as the primary set, MT-Bench human judgments (CC-BY-4.0, expert labels) as the
    second; RewardBench 2 (ODC-BY) has correctness-constructed labels and a best-of-4 format, so
    it is not a human-preference set for this question; parked. Samples downloaded to
    `.cache/data/` only (sha256 in `docs/notes.md`).
  - `scripts/check_secrets.sh` now skips `.cache/` (it scanned the venv).
- **Next:** probes.

## Round 1: plan, 2026-12-03

- **Ran:** probes P1-P10 and Q1-Q3 (`results/probe/`), 17 API calls in total: 8 Decision 1 (all 200),
  7 Flash-Lite generateContent (two 400s for logprobs, one 404 for 2.5 Flash-Lite), 2 models.get.
- **Compute:** 17 calls (total 17 of a proposed 20,000-call cap; by thread: probes 17). USD 0.
- **Review:** not yet; plan review runs next (orchestrator).
- **Decisions:**
  - Decision 1 works on this key and returns per-option probabilities, so the calibration
    promise stands.
  - The baseline judge's confidence is verbalized plus sampled (E3), because 3.5 and 3.1
    Flash-Lite reject logprobs and 2.5 Flash-Lite is closed to new users; this is the closest
    practitioners can get on this API.
  - "Batched with other questions" can only mean same-input questions; judging many pairs per
    request needs packing pairs into one input, a separate experiment (E6). Both kept, because
    a reader asking "can I judge 1,000 pairs per call?" needs the second.
  - Cost is tested per judged pair from usage tokens (H7), since the probe shows question tokens
    are billed (544 vs 820 vs 5,485 input tokens for 1, 3, 100 questions).
  - Thresholds in H1 (ECE 0.05), H2 (3 points), H5 (0.02), H6 (1.2x), H7 (4x; 2.5x per verdict since round 2): picked before any
    full run, from what a practitioner would call "calibrated", "as good" and "flat", and from
    the vendor's "nearly 5x".
  - Flash-Lite free-tier limits are not in the docs; the plan assumes about 1,000 RPD and lists
    what to cut if it is lower.
- **Next:** plan review (stage `plan`, round 1), then Gate A.

## Round 2: plan review P1, 2026-12-03

- **Ran:** probe P11 (`results/probe/probe_big_request.py`, sent 2026-12-02 23:13 UTC): one Decision 1 request with the probe
  pair, `pref_choice` and 999 short `noul` fillers. Accepted on the first try (200), 51,385 input
  tokens, 1,610 ms client, `server-timing` 1,267 ms, `pref_choice` bitwise equal to the
  choice-alone answer (`p11_big_999.json`, `p11_big_log.json`). The fallback sizes (700, 500)
  were not needed.
- **Compute:** 1 call (total 18 API calls of the proposed cap of 12,500 Decision 1 + 7,500
  Flash-Lite requests; by thread: probes 18). USD 0.
- **Review:** 5 lenses (promise, method, coverage, feasibility, scope), 36 findings merged to 29
  gaps; all 25 high/medium confirmed by skeptics (by verdict severity 8 high, 15 medium, 2
  lowered to low), 0 refuted; the 4 lows kept unverified. Ledger P1-1..P1-29.
- **Decisions:**
  - The 999-companion promise and E5(f) stay, since the API admits one ~51k-token request on the
    free tier; E7's 1,000-question column is cut anyway (it serves no hypothesis); the token
    bucket sends an oversized request alone after an idle minute.
  - Flash-Lite runs with no sampling parameters (3.5 Flash-Lite ignores them); E3 is more samples
    of the E2 setting, E8 its repeat noise floor, E9 `thinking_level=medium`. Probe code no
    longer sets temperature.
  - HS3 labels are consensus-filtered: soft label and HS3 ceiling dropped; ceiling and
    per-judgment calibration from MT-Bench multi-judge items.
  - H1 decided on paired Brier, H2 three-outcome equivalence, H5 against K=1 packed, H7 rewritten
    to "at least 2.5x per verdict" (list prices bound it near 3x), H8 "reverses" defined.
  - E2 stays at 993 pairs, not 1,920: all pairs would put FL at 7,240 calls, no margin under 7,500
    and over 7 days at 1,000 RPD. H2 may end inconclusive.
  - `a_better` removed; E10 folded into E5(d) for D1 (thread T6 closed), FL arm +400; E5 noise
    floor +100 D1; E6 K=1 +400 D1; E4 keeps D1 on all 1,253 MTB majority items (the MTB rule
    defined: more than half of all votes, ties counted).
  - Promise narrowed to a pairwise judge and pairwise reward signal; pointwise scoring and MTB
    tie/split items parked in `docs/notes.md`.
  - New totals: D1 8,020 calls / ~18.5M tokens, FL 5,386 calls / ~8.5M tokens, both inside the
    proposed cap (12,500 / 28M and 7,500 / 12M).
- **Next:** Gate A (`docs/gate_a.md`).

## Round 3: slim the plan to one story, 2026-12-03

- **Ran:** nothing; plan, brief, ledger, notes, `docs/checks.md` and `gate_a.md` rewritten.
- **Compute:** 0 calls (total 18). USD 0.
- **Review:** none; author request after the last post drifted (too many comparisons, too much
  detail, repeated "they agree"). New skill rules: `where` column, about four `body` experiments,
  rigor in the repo. Then one fresh subagent consistency read of all state files.
- **One question:** can you trust Decision 1's probabilities as a pairwise judge, and is it a
  better deal than prompting Flash-Lite? Each section hands the next its question: honest
  numbers, then position, then companions (what makes batching safe), then cost.
- **Decisions (one line each):**
  - E1 body: D1 on HS3 both orders feeds calibration/accuracy and the flip headline; now
    `pref_choice` alone, since `pref_score`'s Spearman fed no sentence and a choice-only request is
    also the per-verdict cost basis; its first-order calls double as E5(g), the 12 h repeat.
  - E1/E2 on the same 1,000 random HS3 pairs (was D1 1,920, FL 993 stratified): one set of numbers
    in the body instead of full-set and paired-subset versions; stratification only served
    per-domain results, which are cut.
  - E2 body: the comparison column; without it there is no "better deal".
  - E5 body (independence): kept alone, back-to-back repeat, +99 unrelated, +99 related, +999 on
    30, repeat 12 h apart (E1's call reused, -100 D1); cut +9 (between alone and 99, changes no sentence) and renamed keys (no
    post sentence); D1 wording spread no longer analysed (E10 cut).
  - E7 body, cost part only: $ per verdict and pairs/day from E1/E2 usage, 0 new calls.
  - E7 latency grid cut: the vendor's "flat from 1 to 100 questions" is not part of the deal
    question; per-call latency from E1/E2 logs goes to `docs/checks.md`.
  - E8 repo: FL's flip rate means little without its repeat noise; one sentence.
  - E3 repo, cut to 100 pairs x 5 samples, first order (300 FL, was 1,600): one sentence answering
    "verbalized confidence is weak"; a body section would be a detour.
  - E4 repo, cut to 400 MTB items for both judges (D1 800, FL 800; was D1 2,506, FL 800):
    consensus-filtered HS3 labels make "calibrated" easy to doubt, so one sentence on expert votes
    that disagree; Zheng et al. comparison, per-judgment and turn splits cut.
  - E6 packing parked (`docs/notes.md`): a different request design, reads as a detour.
  - E9 (FL medium thinking) cut: MINIMAL is FL's default; one limitation sentence instead.
  - E10 (wording) cut: one fixed wording, stated in out of scope; no sentence needs the spread.
  - E11 (MTB human ceiling) cut: HS3 has no ceiling and nothing in the body compares to MTB's.
  - E12 new repo row, 0 calls: single-order, log loss, AUROC, Platt fit, `p_a` conflicts, latency
    from E1/E2 records; one sentence in "How it was measured".
  - Hypotheses renumbered to the five the body tests: H1 calibration, H2 accuracy, H3 order, H4
    independence (+9 and key renaming removed), H5 cost (was H7). Old H5 packing (parked), H6
    latency (cut), H8 replication (now the E4 check).
  - Structure: six short sections (about 2,700 words, was 3,600), one point each; the explainer
    section folded into sections 1 and 4 where it is needed; the "How it was measured" note in
    the last section links `docs/checks.md`.
  - New totals: D1 3,230 calls / ~8.2M tokens, FL 3,300 / ~4.8M (was 8,020 / 18.5M and 5,386 /
    8.5M). Proposed cap shrinks to 5,000 / 12.5M (D1) and 5,000 / 7M (FL), USD 0, 7 days.
- **Consistency read:** one fresh subagent, 16 items; all fixed (E5(g) reuses E1, "batching
  safe" narrowed to several questions about one pair, packing gets a limitation sentence, "a day
  later" made "12 h", thread ids defined, check-sentence rule unified, ledger `where`/status and
  out-of-scope lists aligned, leftover latency text removed).
- **Next:** Gate A (`docs/gate_a.md`).

## Round 4: run harness, smoke, launch, 2026-12-03

- **Built:** `bench/data.py` (fixed-seed samples: 1,000 HS3 non-tie pairs with the 100 E5 pairs
  first, 100-pair subset, 400 of the 1,253 MTB majority items), `bench/judges.py` (D1
  `pref_choice` and E5 companions: 99 fillers, 99 related questions, 999 fillers; FL JSON prompt
  with schema, `thinking_level=MINIMAL`, no sampling parameters; parsers), `bench/ratelimit.py`
  (token buckets, usage-corrected token estimates, 429 quota parsing, stop signs, Pacific-midnight
  reset), `bench/run.py` (one process per experiment, one JSON line per request, resume by request
  id, own backoff with SDK retries off, cap counter over all run folders plus probes, `STOP`
  file), `bench/status.py` and `scripts/{run_all,launch,status}.sh`. 28 CPU tests pass
  (`tests/test_bench.py`: parsers, buckets, estimator, quota parsing, stop signs, cap, resume,
  runner with fake clients, FL limit learning). Details in `docs/notes.md` ("Run harness").
- **Smoke** (`results/raw/smoke-2026-12-03/`, 2026-12-02 23:54-23:57 UTC): 36 requests (D1 16,
  FL 20), all 200, every record parsed, no 429. D1: latency 427-911 ms client (first call cold),
  `server-timing` 426-536 ms; E5(f) with 1,000 questions billed 52,633 tokens, 1,355 ms. E5(a)
  and (a') bitwise identical, and E5(d) (99 related questions) on hs3-0178 gave the same
  `pref_choice` probabilities, to the last digit, as E1's alone call on that pair. FL: 14-22 output
  tokens, no thought tokens reported, `finish_reason` STOP, no `p_a`/`better` conflicts in 20;
  its `p_a` is mostly extreme (0, 5, 10, 90-100), which is what H1 measures. FL responses carry
  `x-gemini-service-tier: standard` as the probes did (processing tier, not billing).
- **Launched:** 2026-12-02 23:58:38 UTC (2026-12-03 08:58 KST), run tag `free-2026-12-03`,
  `RUN_TAG=free-2026-12-03 bash scripts/launch.sh` (detached; PIDs in
  `results/raw/free-2026-12-03/logs/`). D1 chain E1, E4_d1, E5 (E5 gated 12 h after E1's
  first-order calls on its pairs); FL chain E2, E8, E4_fl, E3.
- **Flash-Lite limits seen so far:** none (no 429 in the smoke or the first minutes of E2 at 10
  RPM). The runner records them in `fl_limits.jsonl` on the first 429 and stops if the daily
  limit is under 286.
- **First minutes:** by 00:05 UTC E1 170 records, E2 62, no failures, no parse errors, billed/estimated tokens 0.97 (D1) and 0.96 (FL); D1 about 23 requests a minute (TPM-bound), FL about 9.
- **Compute:** smoke 36 requests; cap so far (all tags plus probes) D1 25 requests / 145k tokens,
  FL 27 / 33k at launch. USD 0.
- **Next:** watch status; record FL limits in `docs/notes.md` when the first 429 arrives; E7 and
  E12 analysis on the finished records.

## 2026-12-03 (KST ~12:30): author decision on Flash-Lite pacing

- Author declined a second project (would breach the Gemini API terms on circumventing quotas) and paid tier. Decision: body first. E2 (FL, 1,000 pairs x 2 orders) keeps running first at 500 RPD; when E2 completes (~2026-12-06 afternoon KST), final analysis and the draft start immediately. E8 and E4_fl (repo checks) keep running afterwards and fill the repo tables when done; the post does not wait for them.

## 2026-12-03 04:29 UTC: billing linked, Flash-Lite moves to the paid tier

- Author linked billing to the project (same key). Cap for paid calls: USD 5 (proposed to the author; stop and ask if it would be exceeded). Paid-tier data is not used for training.
- The sleeping FL chain (free-tier 500 RPD) was stopped; `fl_limits.jsonl` (the learned free-tier day limit) was moved to `fl_limits.jsonl.free-tier` so the new runner doesn't apply it; a FL-only chain (E2, E8, E4_fl; E3 still skipped) restarted at 04:29:52 UTC on the same tag and resumed E2 at 468/2000. Records before 04:29 UTC are free tier, after are paid tier; same model, merged as one set.
- Pace: FL_START_RPM 10 (unchanged), so E2 finishes ~07:00 UTC and E8/E4_fl ~08:00 UTC. Expected cost ~USD 1-2 for FL plus E5 on D1.
- 05:26 UTC: FL start rate made configurable (`FL_START_RPM` env, default 10) and the FL chain restarted at 60 RPM on the paid tier (the runner is sequential, ~0.75 s per call, so ~57 calls/min observed, no 429s). E2 resumes at 1,040/2,000; E2+E8+E4_fl expected done by ~06:00 UTC.
- 05:29 UTC: E8 and E4_fl started as separate processes in parallel with E2 (each 60 RPM; ~170 calls/min total on the paid tier). The chain will find them complete when it reaches them.

## 2026-12-03 05:45 UTC: promise revised (author approved)
- Interim on 890 complete pairs: accuracy D1 .776 vs FL .769 (diff CI [-.012, .030]), Brier .155 vs .161 (CI [-.016, .004]), ECE tie, flip rate .134 vs .188 (CI [-.082, -.026]), FL same-input repeat changes 7% of verdicts (E8), D1 3.3x cheaper per pair. MT-Bench E4 interim (200/400) D1 .855 vs FL .835.
- The calibration claim ("better calibrated") is not supported: it is a tie. Per the skill this is a new story, so the author was asked; approved: "same accuracy and calibration, flips less, same answer every time, ~3x cheaper". H1 stays in the post as a tie, reported honestly.
- Next: final summarize when E2 and E4_fl finish (~05:55 UTC); E5 at ~12:00 UTC; then draft against the revised promise.
- 05:50 UTC: E2 complete (2,000/2,000). The free-tier fallbacks in `plan_override.json` (E4_fl cut to 200 items, E3 skipped) were quota-driven, not scope decisions; on the paid tier they are lifted (old file kept as `plan_override.json.free-tier`). E4_fl extends to the full 400 MT-Bench items (matching E4_d1) and E3 runs (FL sampled confidence, 300 calls), ~1,100 FL calls, < USD 1.
- 06:00 UTC: E5 started now instead of waiting for the 12 h gate (E5_GAP_S=0). Author decision: the late repeat E5(g) is dropped from the post and the repo (no new calls were tied to it); H4 is now "bitwise the same alone and beside 99/999 other questions", with the back-to-back repeat (a') as the noise floor. summary.py no longer reports (g).
- 07:24 UTC: E5 complete (430/430, 0 failures). pref_choice probabilities bitwise identical to the alone request in every pair: back-to-back repeat 100/100, +99 related 100/100, +99 unrelated 100/100, +999 unrelated 30/30. H4 holds. All planned experiments done; next: draft against the revised promise.

## 2026-12-03: Phase 3, the post draft

- Draft filled against the revised promise (blog branch `decision1-judge`, `_posts/2026-12-07-gemini-decision-judge.md`); title "A Steadier Judge, Not a Better One: Gemini Decision 1 on Human Preference Pairs".
- New analysis tables, no new calls: `order_swap` and `order_grid` (how far P(response 1 better) moves between the two orders; D1 never by 0.5 or more, FL 89 pairs end to end), and `mean_input_tokens` per E5 condition (1,583 alone, 52,935 with 999 fillers). New figure `docs/figures/order_swap.png`; reliability figure retitled to the tie.
- Cover: three candidates in `docs/figures/covers.png` (A ruler on paper, cost; B fan-out on night, bitwise answers; C order-swap fields on ink); A picked, it adds the cost the title doesn't say.
- Stale text fixed: E3 ran (300 calls, not summarized, not cited); E4_fl covers all 400 items; Flash-Lite's tier switch noted in results.md; E5 heading without the dropped 12 h repeat; README filled.
- Fresh-eyes passes: reader and checker. Fixed: averaging defined, AUROC edge stated, MT-Bench Brier stated as the one CI that excludes zero, "much of why" softened, free-key numbers attributed (documented limit vs observed 429), E5 first order stated, Platt numbers for both judges.
- Not run: the post's code block (no API calls in this phase); run it before publishing.
- Author delegated three draft decisions ("think it over, go with your call"): (1) title becomes "A Steadier, Cheaper Judge: Gemini Decision 1 on Human Preference Pairs" ("Not a Better One" overstates: AUROC and MT-Bench Brier lean to D1 with CIs off zero); (2) "free key" stays out of the subtitle, the paid-tier FL calls are disclosed once in the measurement note, the free-key pairs/day figures stay; (3) cover: the dollar ruler. Applied after the round-2 draft review.
- Author: no free/paid tier talk in the post at all (overrides decision 2 above): drop the free-key pairs/day figures and the paid-tier disclosure from the post body and measurement note; cost stays as USD per verdict at list price. Repo docs keep the tier record. Applied with the round-2 review fixes.

## 2026-12-03: round-2 draft review applied

- 12 verified gaps recorded as D2-1..D2-12 in `docs/ledger.md` (10 done, 2 moot). Author decisions: title "A Steadier, Cheaper Judge: Gemini Decision 1 on Human Preference Pairs"; no free/paid tier wording anywhere in the post (cost at list price only; repo keeps the tier record); cover switched to B (fan-out), redrawn inside the 80 px margin; E3 closed as dropped.
- New repo table `e8_decomp` (FL repeat noise next to its order swap on the same 100 pairs) in `docs/checks.md`.
- The post's snippet was run once as written (1 Decisions call, the only API call since the runs finished): `{'A': 0.9828789370888875, 'B': 0.017121062911112504}`, pasted under it.

## 2026-12-03: cover message and readability pass

- Cover (author): message without numbers, "swap the two responses: one verdict swings, the other holds"; dials kept, left dial labeled "prompted Flash-Lite" (the post's name for the baseline); margins re-measured (top 82, bottom 130, sides 137 px).
- Readability review applied to the post: FL's ignored sampling parameters stated where its settings are (Gemini 3.6 release notes); P(response 1 better) scoped to calibration and accuracy, clip detail left to `analysis/summary.py`; repeat sizes explained (FL 200 = 100 pairs x 2 orders, D1 100 = first order); MT-Bench introduced and both judges named; opening tightened; calibration section compressed with "differently wrong" first; repeat test moved before the swap ("Ask twice, then swap the order"), companion section retitled; TL;DR split into rerun and companion items; one baseline name ("prompted Flash-Lite"); description "a third of the cost"; "bitwise" once; Platt glossed; "Where this can break" as a bold lead-in.
- Figures: baseline named "Flash-Lite (prompted)"; reliability labels placed away from the curve, diagonal, points and each other; title "Calibration error: a tie within the intervals, leaning opposite ways".

## 2026-12-05: post rewritten as a first-person struggle story (published, not announced)

- **Why:** owner feedback on the blog-post skill (struggle story with each wall and its fix, a real
  personal motive, no lone hook line, no slogan ending). The post is live but not announced, so it
  is revised in place; URL, file name and every number stay. No new API calls.
- **Motive (owner-approved, corrected to the true chronology):** the post opens on the general
  need (pairwise judges turn outputs into preference labels) and why Decision 1 was worth trying
  as one. The personal beat sits in the ending: the side project (one model writes short
  explainers, another grades them) started 2026-12-04, the day after these runs, and its grader
  was recorded lenient that day. An earlier draft claimed that grader flipped with order; that was
  not recorded and was removed from the post and the LinkedIn draft. The side project is named
  nowhere; the post does not claim it uses Decision 1.
- **Reverses an earlier decision:** the 2026-12-03 "no free/paid tier talk in the post" rule is
  lifted by the owner's new story: the free-key quota and the billing step are the first wall.
- **Spend, computed from the records at list price** (not a billing statement): Flash-Lite calls
  after billing was linked (2026-12-03 04:29:52 UTC): 2,832 calls, 3.81M input and 55k output
  tokens, USD 1.28; Decision 1 calls after that time (E5, 430 calls, 3.28M input tokens), USD 0.33
  if billed (results.md says Decision 1 stayed on the free tier). Under USD 2 either way, inside
  the USD 5 cap.
- **Outline (headings and the one job of each):**
  1. (opening, no heading) Pairwise judges and their written, asked-for confidence; Decision 1 returns probabilities instead of text, Google says calibrated; I asked if
     it could be a better judge. The plan: 1,000 HelpSteer3 human-labeled pairs, both orders,
     against prompted Flash-Lite. TL;DR.
  2. **Probabilities instead of a written verdict:** what a Decisions request is; the snippet; the
     pairs and the baseline.
  3. **Five hundred calls a day** (wall 1): free key; Flash-Lite stopped at 500 requests/day about
     50 minutes in; 2,000 calls meant four days; a second project to dodge the quota declined
     (terms); billing linked with a USD 5 cap; the rest finished in a little over an hour; spend
     under USD 2.
  4. **The calibration I came for was a tie** (wall 2): interim on 890 pairs, then the full 1,000:
     accuracy, Brier, ECE all tie, differently wrong; the promise had to change. Reliability figure,
     consensus-label caveat.
  5. **Asked twice, and then swapped** (what was different): Flash-Lite changed 7% of verdicts on a
     plain repeat; Decision 1 bitwise identical, also beside 99 or 999 other questions; order swap
     13.2% vs 18.3%, 89 pairs reversed with confidence. Order-swap figure.
  6. **A third of the price per verdict:** $0.31 vs $1.01 per 1,000 pairs, why not 5x.
  7. **When to hand the verdict to Decision 1:** the table, one limits paragraph, how it was
     measured (link checks.md).
  8. Ending (inside 7, no slogan): I went looking for honest probabilities and found a steadier
     verdict; I ran the test before I had a reason to, the side project started the next day and
     its grader was lenient; a steadier verdict is not a stricter one; what I haven't tested.
- **Process:** blog branch `judge-struggle-story`; three fresh-reader rounds on the rendered text,
  saved in `docs/reviews/S1-story/`; LinkedIn draft `docs/linkedin.md` rewritten to the same motive.

## History rewrite (2026-12-05)

History was rewritten on 2026-12-05 to remove personal emails from commit metadata (author and committer now the GitHub noreply address); `docs/commit-map-2026-12-05.txt` maps old commit SHAs to new ones.
