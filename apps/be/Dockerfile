FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libatomic1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY apps/be/pyproject.toml apps/be/uv.lock ./
RUN uv sync --frozen --no-dev

COPY apps/be/*.py apps/be/agent_requests.json ./
COPY apps/be/static ./static
COPY apps/be/scripts ./scripts

ENV PATH="/app/.venv/bin:/root/.hermes/hermes-agent/.hermes/bin:/usr/local/bin:/usr/bin:/bin"
ENV HOME="/root"
ENV SURVEY_DATA_DIR="/app/data"

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
