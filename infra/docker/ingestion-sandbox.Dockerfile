# =============================================================================
# Ingestion Sandbox Dockerfile
# Runs with: network_mode=none, seccomp profile, read-only FS (except /scratch)
# =============================================================================
FROM python:3.11-slim AS base

WORKDIR /app

# Install system deps: libmagic for file-type sniffing, ffmpeg for media
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 libmagic-dev \
    ffmpeg \
    exiftool \
    && rm -rf /var/lib/apt/lists/*

COPY services/ingestion/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/ingestion/app/ ./app/

# Scratch volume for temporary processing (mounted at runtime)
RUN mkdir -p /scratch

EXPOSE 8001

HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
    CMD wget -qO- http://localhost:8001/health | grep -q 'ok' || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
