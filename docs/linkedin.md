# LinkedIn announcement (draft, not posted)

Post: https://bzantium.github.io/posts/gemini-decision-judge/
Repo: https://github.com/bzantium/gemini-decision-judge

Rewritten 2026-12-05 to the post's new motive (a grader in a side project); the earlier draft
opened on the order-swap finding. The side project is not named.

## Post

```
I run a side project where one model writes short explainers and another model grades them. The grader worried me: it was generous, and when I showed it two sets in the other order, it didn't always pick the same one.

So when Google released Gemini Decision 1, a model that returns probabilities instead of text and is said to be well calibrated, I wanted to know if it could be a better judge.

I tested it on human-labeled preference pairs against a prompted Gemini Flash-Lite, each pair shown in both orders. The free quota ran out within the first hour, so I linked billing with a small cap and kept going.

Then the result I came for didn't show up. On calibration, the two judges tied.

What did differ was steadiness. Ask Decision 1 the same thing twice and you get the same probabilities, to the last digit. Swap the two answers and it wavers only where it was unsure anyway, while Flash-Lite sometimes reverses with confidence. It also costs about a third as much.

Not what I went looking for. The walls along the way, the numbers and the code to rerun them:
📝 https://bzantium.github.io/posts/gemini-decision-judge/
💻 https://github.com/bzantium/gemini-decision-judge

#Gemini #LLMJudge #Calibration
```
