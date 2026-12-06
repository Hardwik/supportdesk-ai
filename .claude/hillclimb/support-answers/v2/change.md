Keep specifics while staying short: prompt adds "keep numbers, names and exact settings paths; cut filler, not facts".

**Why:** v1 raised pass rate 22% -> 78% but correct-facts fell 28/30 -> 23/30. Most drops were specific
details trimmed for brevity (30-day trial, 5-25% missed visitors, Paddle as processor, SAML 2.0) or
a missing settings path (a10, a22).

**Change:** one added bullet in the `answerer.py` SYSTEM prompt. Nothing else changed (cases, judge, runner identical to v1).

**Risk to watch:** answers creeping back toward the 120-word limit.
