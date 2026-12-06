"""Step 1 of RAG: turn a folder of Markdown docs into a searchable index.

Pipeline:  read .md files -> clean -> split into chunks -> embed -> save to disk.
Run:  python ingest.py
"""
import json
import re

import numpy as np
from fastembed import TextEmbedding

import config


def page_url(md_path) -> str:
    """docs/custom-props/introduction.md -> https://plausible.io/docs/custom-props/introduction"""
    rel = md_path.relative_to(config.DOCS_DIR).with_suffix("").as_posix()
    return config.DOCS_BASE_URL + ("" if rel == "introduction" else rel)


def clean_markdown(text: str) -> tuple[str, str]:
    """Return (title, body) with front matter, imports and HTML noise removed."""
    title = ""
    fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if fm:
        t = re.search(r"^title:\s*[\"']?(.*?)[\"']?\s*$", fm.group(1), re.M)
        title = t.group(1) if t else ""
        text = text[fm.end():]
    text = re.sub(r"^import .*$", "", text, flags=re.M)          # MDX imports
    text = re.sub(r"<[^>]+>", "", text)                           # HTML tags
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)              # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)          # links -> link text
    text = re.sub(r"\n{3,}", "\n\n", text)
    return title, text.strip()


def split_sections(body: str) -> list[tuple[str, str]]:
    """Split on ## / ### headings so each chunk stays on one topic."""
    parts = re.split(r"^(#{2,3} .+)$", body, flags=re.M)
    sections = [("", parts[0])]
    for i in range(1, len(parts), 2):
        sections.append((parts[i].lstrip("# ").strip(), parts[i + 1]))
    return [(h, t.strip()) for h, t in sections if t.strip()]


def pack(text: str, limit: int) -> list[str]:
    """Group paragraphs into pieces of roughly `limit` characters."""
    pieces, current = [], ""
    for para in text.split("\n\n"):
        if current and len(current) + len(para) > limit:
            pieces.append(current)
            current = ""
        current = f"{current}\n\n{para}" if current else para
    if current:
        pieces.append(current)
    return pieces


def build_chunks() -> list[dict]:
    chunks = []
    for path in sorted(config.DOCS_DIR.rglob("*.md")):
        title, body = clean_markdown(path.read_text(encoding="utf-8"))
        title = title or path.stem.replace("-", " ").title()
        for heading, text in split_sections(body):
            for piece in pack(text, config.CHUNK_CHARS):
                label = f"{title} > {heading}" if heading else title
                chunks.append({
                    "title": label,
                    "url": page_url(path),
                    # The label goes into the embedded text too: it helps search a lot.
                    "text": f"{label}\n\n{piece}",
                })
    return chunks


def main():
    chunks = build_chunks()
    print(f"Built {len(chunks)} chunks from {config.DOCS_DIR}")

    model = TextEmbedding(config.EMBED_MODEL, cache_dir=config.EMBED_CACHE)
    # Small batches keep memory low enough for free build machines (all-at-once got killed on Render)
    vectors = np.array(list(model.passage_embed([c["text"] for c in chunks], batch_size=16)),
                       dtype=np.float32)
    print(f"Embedded {len(vectors)} chunks")
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)   # so dot product = cosine similarity

    np.savez(config.INDEX_PATH, vectors=vectors, chunks=json.dumps(chunks))
    print(f"Saved index {vectors.shape} -> {config.INDEX_PATH}")


if __name__ == "__main__":
    main()
