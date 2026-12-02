# P1 fold-in decisions

All 25 high/medium gaps in merged.json were confirmed by skeptics (verdicts_1..7.json; use the
verdict severity). The 4 lows are kept unverified. One decision per theme:

1. **Big companion requests (idx 0, 22).** Probe once now: one HS3 pair + 999 short noul fillers in
   one request. If rejected (or over the 50k TPM), find the largest filler count that is accepted
   (try ~700, then ~500), at most 4 probe requests. Rename the promise/section claim to the largest
   accepted count; E5(f) uses it. Cut E7's 1,000-question column (grid 4 sizes x 1/10/100).
2. **Flash-Lite settings (idx 1, 7).** Temperature/top_p/top_k are ignored on 3.5 Flash-Lite; drop them
   everywhere (brief, plan, code configs). E2 = default sampling, thinking MINIMAL (= default).
   E3 = k samples of that same setting (reuse E2/E8 calls where possible). E8 = plain repeatability,
   the noise floor for H3's FL flip rate. E9 = thinking_level medium (max_output_tokens raised).
3. **HS3 labels are consensus-filtered (idx 2).** Drop the HS3 soft label and the HS3 part of E11.
   Human ceiling and per-annotator calibration come from MT-Bench items with >= 2 judges. H1 and the
   setup say HS3 calibration is against consensus-filtered labels.
4. **H2 (idx 3).** Three outcomes (TOST style): supported if the paired-bootstrap 95% CI lies inside
   [-3, +3]; false if entirely outside; otherwise inconclusive. Run FL on all 1,920 pairs if the FL
   total stays under the 7,500 cap; else keep 993 and say H2 may end inconclusive.
5. **H8 (idx 4).** "Reverses" = the paired-bootstrap CI of the difference excludes 0 in the opposite
   direction. Applies to the metrics H1/H3 predict a gap on (Brier/ECE, flip rate), not accuracy.
6. **Cost (idx 5, 20, 21, 24).** Unit = one verdict with one probability. D1 priced from choice-only
   usage (E5(a) plus a choice-only request where needed); FL from measured output tokens incl.
   thoughts. Report one call per pair and two (order-averaged). Drop `a_better` from E1/E4. H7
   rewritten: the list-price bound is ~3x; frame the vendor's "nearly 5x" against it; H7 is
   "D1 >= 2.5x cheaper per pair at MINIMAL" (falsifiable); E9's thinking FL ratio separately; the
   three-question cost as a second line.
7. **E6 packing (idx 6).** Add K=1 in the exact packed format/wording; packing effect measured against
   it with a paired bootstrap (+400 D1).
8. **E5 noise floor (idx 12).** Interleaved back-to-back repeat of condition (a) (+100 D1).
9. **Scoring (idx 8).** D1-vs-FL decided on paired Brier and log loss (no binning); H1's "lower than
   FL" clause is decided on Brier. Clip all probabilities to [0.01, 0.99]. FL p_a that contradicts its
   own `better` field: use p_a, count and report conflicts. ECE: 15 equal-width bins for E1/E2, 5 for E3.
   E3 starts at 100 pairs, 10 samples per order (reusing E2/E8 calls).
10. **Length (idx 9).** Analysis only: longer-wins baseline (57.9% overall, per domain), each judge's
    agreement with "longer", accuracy split by whether the human-preferred response is longer,
    and single-order ECE (each order alone).
11. **E7 latency (idx 10).** Round-robin cell order (one call per cell per round, 10 rounds), same pacing
    gap before every call (> keepalive 5 s is fine, but equal), server-timing ratio with bootstrap CI.
12. **Free tier (idx 11).** One row per judge: pairs per minute and per day on the free tier, from
    measured tokens/request and observed limits (FL's from AI Studio or the first 429).
13. **E10 wording (idx 13, scope 27).** D1 paraphrases ride in E5(d) (no separate thread T6); FL runs
    the same two paraphrases on 100 pairs x 2 orders (+400 FL).
14. **Pointwise (idx 14).** Narrow the promise to a pairwise judge / pairwise reward signal; park
    pointwise scoring in notes.md "Parked threads".
15. **Single-order (idx 15).** Core table reports single-order (each order, random order) next to
    order-averaged.
16. **AUROC + recalibration (idx 16).** Add AUROC, and ECE/Brier after Platt scaling fit on a 50% split.
17. **MT-Bench reference (idx 17).** E4 also computes per-judgment agreement without ties, turn 1 and
    turn 2 separately, next to Zheng et al. Table 5a (GPT-4 vs human 66%/85%, human-human 63%/81%,
    first turn; S1 counts inconsistent votes as ties). Cite, don't re-run.
18. **Token budget (idx 18, 19).** Recompute with context (mean 5,819 chars per pair). The harness
    rate limiter estimates tokens from characters per domain, corrects from returned usage; no
    countTokens for D1.
19. **Counts (idx 25 and lows).** STEM 243 (E2 = 993); MT-Bench majority rule defined in code; report
    the single-judge share. Tie/split items parked. E4 keeps D1 on all non-tie items (lowered to low).
