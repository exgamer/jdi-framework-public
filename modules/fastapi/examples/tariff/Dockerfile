# Сборка: зависимости по uv.lock (--frozen: lock не меняется), затем код; байткод — заранее
FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project --no-editable
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-editable

# Запуск: без uv и исходников, непривилегированный пользователь; миграции — тем же образом отдельной командой:
#   docker run --rm <образ> alembic upgrade head
FROM python:3.14-slim
RUN groupadd --system app && useradd --system --gid app --no-create-home app
WORKDIR /app
COPY --from=build --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app migrations ./migrations
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
# graceful shutdown до 20 с — меньше terminationGracePeriodSeconds оркестратора; заголовки прокси — только от сети ingress
CMD ["uvicorn", "parking_service.bootstrap.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "10.0.0.0/8", "--timeout-graceful-shutdown", "20", "--no-access-log"]
