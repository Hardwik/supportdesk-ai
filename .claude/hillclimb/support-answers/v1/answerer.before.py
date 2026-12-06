"""Step 3 of RAG: ask Claude to answer using ONLY the retrieved chunks, with citations."""
import anthropic

import config

SYSTEM = f"""You are the support assistant for {config.PRODUCT_NAME}.
Answer the customer's question using only the documentation excerpts provided.
- Be concise and practical. Use numbered steps for how-to questions.
- If the excerpts don't contain the answer, say you couldn't find it in the docs and
  suggest contacting the support team. Never invent features, settings or prices."""

config.load_api_key()
client = anthropic.Anthropic()


def answer(question: str, chunks: list[dict]) -> dict:
    # Each chunk becomes a "document" block; Claude can then cite exact passages from it.
    documents = [
        {
            "type": "document",
            "source": {"type": "text", "media_type": "text/plain", "data": c["text"]},
            "title": c["title"],
            "citations": {"enabled": True},
        }
        for c in chunks
    ]

    response = client.beta.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=config.MAX_TOKENS,
        output_config={"effort": config.EFFORT},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",      # if the model declines, the API retries on a fallback model
        system=SYSTEM,
        messages=[{"role": "user", "content": [*documents, {"type": "text", "text": question}]}],
    )

    meta = {"model": response.model, "stop_reason": response.stop_reason, "usage": response.usage}
    if response.stop_reason == "refusal":
        return {"text": "Sorry, I can't help with that request.", "sources": [], **meta}

    # Rebuild the answer text with [1], [2] markers pointing at source pages.
    sources: list[dict] = []          # unique pages, in order of first citation
    text = ""
    for block in response.content:
        if block.type != "text":
            continue                  # skip thinking blocks etc.
        text += block.text
        markers = set()
        for cite in block.citations or []:
            chunk = chunks[cite.document_index]
            match = next((s for s in sources if s["url"] == chunk["url"]), None)
            if match is None:
                match = {"n": len(sources) + 1, "title": chunk["title"], "url": chunk["url"]}
                sources.append(match)
            markers.add(match["n"])
        if markers:
            text += "".join(f" [{n}]" for n in sorted(markers))

    return {"text": text.strip(), "sources": sources, **meta}
