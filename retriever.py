"""Step 2 of RAG: find the doc chunks most relevant to a question."""
import json

import numpy as np
from fastembed import TextEmbedding

import config


class Retriever:
    def __init__(self):
        data = np.load(config.INDEX_PATH)
        self.vectors = data["vectors"]
        self.chunks = json.loads(str(data["chunks"]))
        self.model = TextEmbedding(config.EMBED_MODEL, cache_dir=config.EMBED_CACHE)

    def search(self, question: str, k: int = config.TOP_K) -> list[dict]:
        q = np.array(next(iter(self.model.query_embed([question]))), dtype=np.float32)
        q /= np.linalg.norm(q)
        scores = self.vectors @ q                      # cosine similarity with every chunk
        best = np.argsort(-scores)[:k]
        return [{**self.chunks[i], "score": float(scores[i])} for i in best]
