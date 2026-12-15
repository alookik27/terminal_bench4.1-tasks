#
# Non-canonical python:3.11-slim-bookworm: the replacement is required to run on
# CPython 3.11 stdlib. An ECR 3.12/3.13 canonical image would accept syntax the
# deployment constraint forbids.

FROM python:3.11-bookworm@sha256:44a0a52367a650db49c0a09d2ecf3abf3940061538a3ec6ae456ba251bd3b149 AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*
COPY convert.c /convert.c
RUN gcc -std=c11 -O2 -static -s /convert.c -o /convert

FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        binutils \
        gdb \
        tmux \
        asciinema \
        file \
        vim-common \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace
RUN mkdir -p /workspace/impl
COPY --from=build /convert /workspace/vendor/convert
COPY data/samples/ /workspace/samples/
