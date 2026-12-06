# SupportDesk AI

**An AI support assistant that answers customer questions from a product's documentation, cites the source for every claim, and says "I don't know" instead of making things up.**

Built as a working demo on the public docs of [Plausible Analytics](https://plausible.io), a real SaaS product with 153 help pages. The same pipeline works for any help center, wiki or folder of docs.

### ▶ [Try the live demo](https://supportdesk-ai-h070.onrender.com/)

[![Demo preview](demo/media/demo-preview.gif)](https://github.com/Hardwik/supportdesk-ai/releases/download/v1.0/supportdesk-demo.mp4)

<sub>🎬 [Watch the full 73-second demo with voiceover](https://github.com/Hardwik/supportdesk-ai/releases/download/v1.0/supportdesk-demo.mp4)</sub>
<sub>Hosted on a free tier: if nobody has used it for a while, the first load takes about a minute to wake up. Questions are rate-limited per visitor and per day.</sub>

> Independent demo. Not affiliated with or endorsed by Plausible. Their documentation is used under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

---

## Results

Measured on a 40-question test set (30 answerable, 6 unanswerable and 4 adversarial questions), graded by a separate model against facts verified in the docs:

| | Baseline | v1: shorter replies | **v2: shorter + keep specifics** |
|---|---|---|---|
| **Pass rate** (correct + grounded + ≤120 words) | 22% | 78% | **88%** |
| No made-up claims | 38/40 | 38/40 | **40/40** |
| Unanswerable/adversarial handled correctly* | 10/10 | 9/10 | 10/10 |
| Median answer length | 180 words | 70 | **75** |
| Median response time | 5.1 s | 2.9 s | **2.8 s** |
| Cost per answer | $0.024 | $0.018 | **$0.018** |

\*Ignoring the 120-word length limit; the pass rate in the first row includes it.

**Summary:** the pass rate went from 22% to 88% while answers got 58% shorter, 45% faster and 22% cheaper, with zero unsupported claims.

v3 added a guard against off-topic and prompt-injection messages after manual testing found a weakness. It passed 12/13 on the targeted unanswerable/adversarial set (43-question set, full re-run pending).

<details>
<summary>What the evaluation checks</summary>

| Check | How |
|---|---|
| Found the right page | Programmatic: expected doc page in the top 6 search results (31/31) |
| Cited the right page | Programmatic: expected page among the answer's citations |
| Correct facts | Judge model checks each required fact, one yes/no per fact |
| Grounded | Judge model checks that every claim is supported by the retrieved excerpts |
| Concise | Programmatic: ≤120 words, citation markers excluded |
| Handles "I don't know" / tricks | Judge model checks the expected behavior: admits gaps, resists prompt injection, corrects false premises, doesn't invent discounts |

The grader was validated before use: it fails an empty answer, "I don't know" and a confidently wrong answer, and passes a correct one. Each version's exact change is recorded in `.claude/hillclimb/support-answers/v*/change.md`.
</details>

---

## How it works

```
153 doc pages ──► ingest.py ──► 1,155 chunks + embeddings (local, free)
                                          │
Customer question ──► retriever.py ──► 6 most relevant chunks (cosine similarity)
                                          │
                     answerer.py ──► Claude answers ONLY from those chunks,
                                     with native citations ──► answer + [1][2] sources
```

- **Chunking:** split at headings, about 1,500 characters per chunk, with the page and section title prepended so search knows the context.
- **Embeddings:** `BAAI/bge-small-en-v1.5` via `fastembed`. Runs on CPU with no API cost.
- **Answering:** Claude (`claude-opus-5-5`) receives each chunk as a document with **citations enabled**, so every claim maps to the exact passage it came from.
- **Guardrails:** answers only from the docs, admits when something isn't covered, declines off-topic and injection attempts, and is rate-limited per visitor and per day to cap spending.

## Project layout

| File | Purpose |
|---|---|
| `config.py` | All settings: docs source, model, chunk size, top-k |
| `ingest.py` | Docs → cleaned chunks → embeddings → `data/index.npz` |
| `retriever.py` | Semantic search over the index |
| `answerer.py` | Prompt + Claude call + citation formatting |
| `app.py`, `static/index.html` | Web chat UI (FastAPI) with rate limits |
| `ask.py` | Command-line version |
| `evals/` | Test cases, grader and runner |

## Run it yourself

```bash
git clone https://github.com/plausible/docs.git data/plausible-docs   # the knowledge source
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # (macOS/Linux: .venv/bin/pip)
export ANTHROPIC_API_KEY=sk-ant-...                                     # Windows: setx ANTHROPIC_API_KEY "sk-ant-..."
python ingest.py                                                        # build the search index (~1 min)
python -m uvicorn app:app --port 8000                                   # open http://localhost:8000
```

Command line: `python ask.py "How do I exclude my own visits?"`. Add `--search-only` to test search without calling the API.

Run the evaluation: `python evals/run_eval.py --approve-harness` (about $1 for the full set).

## Using it for your own docs

Point `DOCS_DIR` and `DOCS_BASE_URL` in `config.py` at your Markdown docs, update `PRODUCT_NAME`, run `ingest.py`, and write 30–50 test questions in `evals/make_cases.py` from your real support tickets. Other sources (a website sitemap, Notion, Zendesk, PDFs) need only a different loader in `ingest.py`.

## Known limitations

- Two test questions fail because search finds the right page but not the section with the click-by-click steps. Next improvement: include neighboring sections of a matched page.
- Single-run scores are precise to about ±10 points on 40 questions. The 22% → 88% change is far larger than that; smaller differences between versions are not conclusive.
