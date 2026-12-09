FROM python:3.14-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.10.8 /uv /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /srv

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project


FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.10.8 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PATH="/srv/.venv/bin:$PATH"

WORKDIR /srv

COPY --from=builder /srv/.venv /srv/.venv
COPY app ./app
COPY bootstrap ./bootstrap
COPY alembic.ini ./
COPY migrations ./migrations

CMD ["python", "-m", "app.main"]
