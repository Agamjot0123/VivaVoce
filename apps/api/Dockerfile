# VivaVoce API (+ arq worker). Build from the repository root:
#   docker build -f apps/api/Dockerfile -t vivavoce-api .
# The image keeps the repo layout (/app/apps/api + /app/seed) because settings.seed_dir is resolved
# relative to the project root.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

# ffmpeg → 16 kHz WAV for ASR (D08); pango/harfbuzz/fonts → WeasyPrint PDF export (D09); curl → healthcheck
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b \
      libfontconfig1 fonts-dejavu-core curl \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

WORKDIR /app/apps/api
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --frozen --no-dev --extra redis --extra pdf --no-install-project

COPY apps/api/ ./
COPY seed/ /app/seed/
ENV PATH="/app/apps/api/.venv/bin:$PATH"

RUN useradd --create-home --uid 10001 app \
 && mkdir -p data/uploads \
 && chown -R app:app /app/apps/api/data /app/seed \
 && chmod +x docker-entrypoint.sh
USER app

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
  CMD curl -fsS http://localhost:8000/healthz || exit 1
ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
