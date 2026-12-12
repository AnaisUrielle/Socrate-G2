# Build context: repository root (docker build -f deploy/Dockerfile .)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_MODULE=gateway.main:app \
    DB_PATH=/data/socrate.db

WORKDIR /app

# Dependencies first, so this layer is cached when only code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only what the running service needs (no tests, docs or eval)
COPY contracts/ contracts/
COPY engine/ engine/
COPY gateway/ gateway/
COPY app/ app/
COPY prompts/ prompts/
COPY deploy/ deploy/

# Run as a non-root user; /data holds the SQLite file
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/docs')"


CMD ["sh", "-c", "exec uvicorn ${APP_MODULE} --host 0.0.0.0 --port 8000"]