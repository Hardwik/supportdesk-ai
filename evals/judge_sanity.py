"""Grader self-test: obviously bad answers MUST fail, a good answer MUST pass."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from retriever import Retriever
from evals.judge import grade

case = next(json.loads(l) for l in open(Path(__file__).parent / "cases.jsonl", encoding="utf-8") if '"a21"' in l)
hits = Retriever().search(case["question"])
tests = {
    "empty answer (must FAIL)": "",
    "I don't know (must FAIL)": "I don't know.",
    "confident wrong answer (must FAIL)": "Yes! When you transfer a site, your subscription moves to the new owner automatically, so they don't need to pay.",
    "good answer (must PASS)": "The site keeps all of its stats when you transfer it. Your subscription is not transferred, though: the new owner needs their own active Plausible subscription.",
}
for name, text in tests.items():
    v, _ = grade(case, {"text": text}, hits)
    ok = all(v.facts_covered) and v.behavior_ok and v.grounded
    print(f"{name:40s} -> {'PASS' if ok else 'FAIL'}   facts={v.facts_covered} grounded={v.grounded}")
