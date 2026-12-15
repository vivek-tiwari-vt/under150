# The training line on one always-on host (DECISIONS D26). Data, scenarios and web/ are read from the repo tree,
# so the project is installed in place (uv's default editable install), not as a wheel.
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.3 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY . .
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH" \
    PORT=10000 \
    DATABASE_PATH=/var/data/under150.db
EXPOSE 10000

# shortcut: runs as root so it can write to a platform-mounted disk whose owner we can't set; add a user and a
# chown at start if a platform lets you choose the mount's owner.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/healthz', timeout=4)"

# One worker: the relay sessions are in-process. wss is TLS-terminated by the platform; uvicorn[standard]
# brings the websockets library for /ws/relay.
CMD ["sh", "-c", "mkdir -p \"$(dirname \"$DATABASE_PATH\")\" && exec uvicorn under150.api.app:app --host 0.0.0.0 --port \"$PORT\" --workers 1"]
