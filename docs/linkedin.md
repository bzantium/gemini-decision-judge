# LinkedIn announcement (draft, not posted)

Post: https://bzantium.github.io/posts/gemini-decision-judge/
Repo: https://github.com/bzantium/gemini-decision-judge

Rewritten 2026-12-05 to the post's framing (the general need for pairwise judges first; the side
project, started the day after the runs, at the end). The side project is not named. Checked: the
first Flash-Lite 429 came at 00:49:26 UTC, 51 minutes after launch (23:58:38 UTC), so "within the
first hour" holds.

## Post

```
A pairwise judge looks at two answers and says which is better. A lot of preference labels, checkpoint rankings and data filters come from one, usually a prompted LLM whose confidence is just a number it writes down.

So when Google released Gemini Decision 1, a model that returns probabilities instead of text and is said to be well calibrated, I wanted to know if it could be a better judge.

I tested it on human-labeled preference pairs against a prompted Gemini Flash-Lite, each pair shown in both orders. The free quota ran out within the first hour, so I linked billing with a small cap and kept going.

Then the result I came for didn't show up. On calibration, the two judges tied.

What did differ was steadiness. Ask Decision 1 the same thing twice and you get the same probabilities, to the last digit. Swap the two answers and it wavers only where it was unsure anyway, while Flash-Lite sometimes reverses with confidence. It also costs about a third as much.

The day after the test, I started a side project where one model writes short explainers and another grades them, and the grader was lenient. That's when the question stopped being academic.

The walls along the way, the numbers and the code to rerun them:
📝 https://bzantium.github.io/posts/gemini-decision-judge/
💻 https://github.com/bzantium/gemini-decision-judge

#Gemini #LLMJudge #Calibration
```
