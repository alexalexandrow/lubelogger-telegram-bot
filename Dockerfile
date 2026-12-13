FROM docker.io/library/python:3.15-alpine3.25 AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-build

FROM docker.io/library/python:3.15-alpine3.25 AS runtime
LABEL org.opencontainers.image.source="https://github.com/alexalexandrow/odobot" \
      org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.title="OdoBot"

RUN apk upgrade --no-cache \
    && apk add --no-cache tzdata \
    && rm -rf /usr/local/lib/python3.15/site-packages/pip \
       /usr/local/lib/python3.15/site-packages/pip-*.dist-info /usr/local/bin/pip* \
    && addgroup -g 10001 app \
    && adduser -D -H -u 10001 -G app -s /sbin/nologin app \
    && mkdir /data && chown app:app /data && chmod 0700 /data

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY bot/ ./bot/
COPY LICENSE THIRD_PARTY_NOTICES.md pyproject.toml uv.lock ./
COPY LICENSES/ ./LICENSES/
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    BOT_HEALTHCHECK=1

USER 10001:10001
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 CMD ["python", "-m", "bot.health"]
CMD ["python", "-m", "bot.main"]
