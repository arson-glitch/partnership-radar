FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY config ./config
RUN uv sync --locked --no-dev
CMD ["uv", "run", "--no-sync", "uvicorn", "radar.service:app", "--host", "0.0.0.0", "--port", "8000"]
