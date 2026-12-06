# Container for the live demo (Render, or any Docker host)
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
USER user
WORKDIR /home/user/app
ENV PATH="/home/user/.local/bin:$PATH" PYTHONUNBUFFERED=1

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user . .

# Build the knowledge base at image build time: download docs, embed them once
RUN git clone --depth 1 https://github.com/plausible/docs.git data/plausible-docs \
 && python ingest.py

# Hosts like Render tell the app which port to use through $PORT
EXPOSE 10000
CMD ["sh", "-c", "python -m uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"]
