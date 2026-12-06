Shorter replies: system prompt asks for a direct first sentence, <100 words, <=4 steps; citations shown once per paragraph.

**Why:** baseline failed 30/40 cases on length alone (median 180 words) while accuracy was 28/30.
The owner wants replies short enough to skim in a chat widget and less cluttered citation markers.

**Changes**
- `answerer.py` SYSTEM prompt: answer first, under 100 words, at most 4 steps, drop side tips.
- `answerer.py` `tidy_markers`: one marker group per paragraph instead of after every sentence (display only).
- `evals/cases.jsonl` + `run_eval.py`: a20 also accepts the equally-correct "agencies-and-freelancers" page
  (baseline re-scored on saved URLs; pass unaffected).

**Risk to watch:** shorter answers may drop required facts (multi-part cases like a02, a04, a21).
