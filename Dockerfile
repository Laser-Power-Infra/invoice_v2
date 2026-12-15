FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.3 /uv /uvx /bin/

# OpenCV (used by rapidocr) needs these shared libraries on slim; tzdata for TZ in docker-compose.yml
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Only the app: samples, uploads and .env never go into the image (.env is mounted, see docker-compose.yml)
COPY *.py ./
COPY static ./static
EXPOSE 6028
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "6028"]
