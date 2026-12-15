FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        clang \
        libclang-rt-18-dev \
        binutils \
        util-linux \
        passwd \
        ca-certificates \
        curl \
    && useradd --uid 12000 --system --no-create-home grader \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 /uv /usr/local/bin/uv

WORKDIR /opt/verifier
COPY pyproject.toml uv.lock ./
RUN uv python install 3.11 \
    && uv sync --locked --no-install-project --no-cache

WORKDIR /tests
RUN mkdir -p /workspace/ipc_engine /logs/verifier
COPY . /tests/
RUN chmod 700 /tests
