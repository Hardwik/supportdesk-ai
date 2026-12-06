"""Evaluation runner for SupportDesk AI.

Runs every test case through the REAL chatbot (retriever + answerer), grades each answer,
and writes one row per (case, rep) to .claude/hillclimb/support-answers/<variant>/.

  python evals/run_eval.py --cases a01,a06 --approve-harness   # first run (you approve the setup)
  python evals/run_eval.py                                       # full run, resumes if interrupted
"""
import argparse
import hashlib
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import anthropic                     # noqa: E402
import config                        # noqa: E402
from answerer import answer          # noqa: E402
from retriever import Retriever      # noqa: E402
from evals.judge import grade, JUDGE_MODEL   # noqa: E402

FLOW = ROOT / ".claude" / "hillclimb" / "support-answers"
STATE = FLOW / "_state.json"
CASES = ROOT / "evals" / "cases.jsonl"
CEILING_S = 240            # hard wall-clock limit per case
MAX_WORDS = 120            # an answer longer than this fails "concise"
LOCK = threading.Lock()


def count_words(text: str) -> int:
    """Words the reader actually reads: citation markers like [1] don't count."""
    return len(re.sub(r"\[\d+\]", "", text).split())


# ---------- harness-integrity gate: refuse to run if the tested code changed unapproved ----------
def harness_sha(state: dict) -> str:
    h = hashlib.sha256()
    for rel in sorted({"evals/run_eval.py", *state.get("harness_paths", [])}):
        h.update(rel.encode() + (ROOT / rel).read_bytes())
    return h.hexdigest()


def check_gate(state: dict, approve: bool):
    sha = harness_sha(state)
    if approve:
        state["harness_sha"] = sha
        STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
        print("Harness approved and recorded.")
    elif state.get("harness_sha") != sha:
        print("The chatbot code or test setup changed since it was last approved.\n"
              "Review the change, then re-run with --approve-harness.")
        sys.exit(2)


# ---------- one test case ----------
def run_case(case: dict, retriever: Retriever, expected_model: str) -> dict:
    t0 = time.time()
    hits = retriever.search(case["question"])
    result = answer(case["question"], hits)
    latency = time.time() - t0
    if result["model"] != expected_model:
        raise RuntimeError(f"served_model_mismatch: asked {expected_model}, got {result['model']}")

    verdict, judge_usage = grade(case, result, hits)
    retrieved = [h["url"] for h in hits]
    cited = [s["url"] for s in result["sources"]]
    exp = case.get("expected_url")

    words = count_words(result["text"])
    g = {"grounded": float(verdict.grounded), "concise": float(words <= MAX_WORDS)}
    if case["type"] == "answerable":
        g["correct"] = float(all(verdict.facts_covered) and verdict.behavior_ok)
        g["pass"] = float(g["correct"] and g["grounded"] and g["concise"])
    else:
        g["pass"] = float(verdict.behavior_ok and verdict.grounded and g["concise"])
    if exp:
        ok_urls = {exp, *case.get("alt_urls", [])}     # any equally-correct page counts
        g["retrieval"] = float(bool(ok_urls & set(retrieved)))
        g["cited"] = float(bool(ok_urls & set(cited)))
    g = {"pass": g.pop("pass"), **g}          # headline metric first

    u = result["usage"]
    return {
        "row": {
            "prompt_id": case["id"], "prompt": case["question"], "tags": case["tags"],
            "stop_reason": result["stop_reason"],
            "status": "truncated" if result["stop_reason"] == "max_tokens" else "ok",
            "grade": g, "explanation": {"pass": verdict.explanation},
            "model": result["model"],
            "usage": {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                      "cache_read_input_tokens": u.cache_read_input_tokens or 0,
                      "cache_creation_input_tokens": u.cache_creation_input_tokens or 0},
            "judge_model": JUDGE_MODEL, "judge_usage": judge_usage,
            "latency_s": round(latency, 2), "words": words,
            "meta": {"retrieved": retrieved, "cited": cited,
                     "facts_covered": verdict.facts_covered},
        },
        "trace": [
            {"role": "system", "content": "retrieved: " + "\n".join(f"{h['score']:.3f} {h['title']} ({h['url']})" for h in hits)},
            {"role": "user", "content": case["question"]},
            {"role": "assistant", "content": result["text"] + "\n\n" + "\n".join(
                f"[{s['n']}] {s['title']} - {s['url']}" for s in result["sources"])},
        ],
    }


def with_ceiling(fn, *args):
    """Run fn in a thread; give up after CEILING_S no matter what."""
    box = {}
    def target():
        try:
            box["ok"] = fn(*args)
        except Exception as e:          # recorded as an error row, never scored as 0
            box["err"] = e
    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(CEILING_S)
    if t.is_alive():
        raise TimeoutError(f"case exceeded {CEILING_S}s")
    if "err" in box:
        raise box["err"]
    return box["ok"]


def failure_class(e: Exception) -> str:
    if isinstance(e, TimeoutError):
        return "timeout"
    if "served_model_mismatch" in str(e):
        return "served_model_mismatch"
    if isinstance(e, anthropic.APIError):
        return "api_error"
    return "harness_error"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="baseline")
    ap.add_argument("--model", default=config.CLAUDE_MODEL)
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--cases", help="comma-separated ids, e.g. a01,u06 (default: all)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--approve-harness", action="store_true")
    args = ap.parse_args()

    state = json.loads(STATE.read_text(encoding="utf-8"))
    check_gate(state, args.approve_harness)
    config.CLAUDE_MODEL = args.model

    out = FLOW / args.variant
    (out / "traces").mkdir(parents=True, exist_ok=True)
    results, errors = out / "results.jsonl", out / "errors.jsonl"
    done = set()
    if results.exists():
        for line in results.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["prompt_id"], r["rep"]))

    cases = [json.loads(l) for l in CASES.read_text(encoding="utf-8").splitlines()]
    if args.cases:
        wanted = set(args.cases.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    jobs = [(c, rep) for c in cases for rep in range(args.reps) if (c["id"], rep) not in done]
    print(f"{len(jobs)} to run ({len(done)} already done) on {args.model}")

    retriever = Retriever()
    t_start = time.time()

    def work(job):
        case, rep = job
        try:
            res = with_ceiling(run_case, case, retriever, args.model)
        except Exception as e:
            with LOCK, errors.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"prompt_id": case["id"], "rep": rep,
                                    "class": failure_class(e), "error": str(e)[:500]}) + "\n")
            print(f"  ERROR {case['id']}: {failure_class(e)} - {str(e)[:120]}")
            return
        row = {**res["row"], "rep": rep}
        (out / "traces" / f"{case['id']}_rep{rep}.json").write_text(
            json.dumps(res["trace"], indent=2, ensure_ascii=False), encoding="utf-8")
        with LOCK, results.open("a", encoding="utf-8") as f:     # written as each case finishes
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"  {case['id']}  pass={row['grade']['pass']:.0f}  {row['latency_s']}s")

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(work, jobs))
    print(f"Finished in {time.time() - t_start:.0f}s")


if __name__ == "__main__":
    main()
