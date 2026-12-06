"""Command-line demo.  Usage:  python ask.py "How do I exclude my own visits?"
Add --search-only to see retrieval results without calling Claude (free)."""
import sys

from retriever import Retriever


def main():
    args = [a for a in sys.argv[1:] if a != "--search-only"]
    question = " ".join(args) or "How do I exclude my own visits from my stats?"
    hits = Retriever().search(question)

    if "--search-only" in sys.argv:
        for h in hits:
            print(f"{h['score']:.3f}  {h['title']}  ({h['url']})")
        return

    from answerer import answer   # imported here so --search-only works without an API key
    result = answer(question, hits)
    print(result["text"], "\n")
    for s in result["sources"]:
        print(f"[{s['n']}] {s['title']} - {s['url']}")
    u = result["usage"]
    print(f"\n(tokens: {u.input_tokens} in / {u.output_tokens} out)")


if __name__ == "__main__":
    main()
