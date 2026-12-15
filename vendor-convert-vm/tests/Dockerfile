FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
RUN apt-get update \
    && apt-get install -y --no-install-recommends util-linux passwd \
    && useradd --uid 12000 --system --no-create-home grader \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 /uv /usr/local/bin/uv
WORKDIR /opt/verifier
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-cache
WORKDIR /tests
RUN mkdir -p /workspace/impl /logs/verifier
COPY . /tests/
RUN chmod 700 /tests
