# Build context: the repository root (see render.yaml). Only the needed folders are copied - never .env.
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
COPY backend-python/requirements.txt backend-python/requirements.txt
RUN pip install -r backend-python/requirements.txt
COPY backend-python/app backend-python/app
COPY backend-python/scripts backend-python/scripts
COPY database database
RUN useradd --create-home app && mkdir -p backend-python/uploads && chown -R app backend-python/uploads
USER app
WORKDIR /srv/backend-python
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-proxy-headers --no-server-header --ws none --http h11 --limit-concurrency 64 --backlog 128 --timeout-keep-alive 5 --timeout-graceful-shutdown 30 --h11-max-incomplete-event-size 16384"]
