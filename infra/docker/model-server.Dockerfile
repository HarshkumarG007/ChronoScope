# =============================================================================
# Model Server Dockerfile
# GPU mode: use docker-compose.gpu.yml overlay
# =============================================================================
FROM python:3.11-slim AS base

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl wget ffmpeg && \
    rm -rf /var/lib/apt/lists/*

COPY services/model-server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/model-server/app/ ./app/

# Model weights mounted at runtime
VOLUME ["/models"]

EXPOSE 8003

HEALTHCHECK --interval=15s --timeout=10s --retries=5 --start-period=60s \
    CMD wget -qO- http://localhost:8003/health | grep -q 'ok' || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
