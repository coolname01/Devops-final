# syntax=docker/dockerfile:1
FROM python:3.12-slim

ARG APP_VERSION=0.0.0-dev
ARG VCS_REF=unknown

LABEL org.opencontainers.image.title="todo-service" \
      org.opencontainers.image.description="Todo REST service (DevOps final project)" \
      org.opencontainers.image.source="https://github.com/coolname01/Devops-final" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    APP_VERSION=${APP_VERSION}

WORKDIR /app

RUN groupadd --system app && useradd --system --gid app --no-create-home app

# Dependencies layer: rebuilt only when requirements.txt changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

USER app

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"APP_PORT\", \"8000\")}/health', timeout=2)" || exit 1

CMD ["python", "-m", "app.main"]
