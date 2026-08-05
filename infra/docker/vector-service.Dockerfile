FROM python:3.11-slim AS base
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl wget && rm -rf /var/lib/apt/lists/*
COPY services/vector-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/vector-service/app/ ./app/
VOLUME ["/models"]
EXPOSE 8005
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005"]
