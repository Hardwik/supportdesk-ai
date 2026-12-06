"""Web server for the SupportDesk AI demo.

Run locally:   .venv/Scripts/python.exe -m uvicorn app:app --port 8000
Then open:     http://localhost:8000
"""
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import config
from answerer import answer
from retriever import Retriever

# --- Spending guards: this demo is public and every question costs ~$0.02 ---------------
PER_VISITOR_PER_HOUR = int(os.environ.get("PER_VISITOR_PER_HOUR", 10))
DAILY_LIMIT = int(os.environ.get("DAILY_LIMIT", 150))   # whole site: 150 ~= $3/day max
MAX_QUESTION_CHARS = 500

app = FastAPI(title="SupportDesk AI")
retriever = Retriever()          # load the search index once at startup
STATIC = Path(__file__).parent / "static"

visitor_log: dict[str, deque] = defaultdict(deque)
daily = {"day": time.strftime("%Y-%m-%d"), "count": 0}


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=MAX_QUESTION_CHARS)


def check_limits(ip: str):
    today = time.strftime("%Y-%m-%d")
    if daily["day"] != today:
        daily.update(day=today, count=0)
    if daily["count"] >= DAILY_LIMIT:
        raise HTTPException(429, "The demo has reached today's question limit. Please try again tomorrow.")
    log, now = visitor_log[ip], time.time()
    while log and now - log[0] > 3600:
        log.popleft()
    if len(log) >= PER_VISITOR_PER_HOUR:
        raise HTTPException(429, "You've asked a lot of questions! Please wait a bit before asking more.")
    log.append(now)
    daily["count"] += 1


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info():
    return {"product": config.PRODUCT_NAME, "model": config.CLAUDE_MODEL}


@app.post("/api/ask")
def ask(q: Question, request: Request):
    # Behind a host like Hugging Face the real visitor IP is in X-Forwarded-For
    ip = (request.headers.get("x-forwarded-for") or request.client.host).split(",")[0].strip()
    check_limits(ip)
    t0 = time.time()
    hits = retriever.search(q.question)
    result = answer(q.question, hits)
    return {
        "answer": result["text"],
        "sources": result["sources"],
        "seconds": round(time.time() - t0, 1),
    }
