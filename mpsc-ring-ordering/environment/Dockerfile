# Non-canonical ubuntu:24.04: needs clang + ThreadSanitizer runtime for a C++
# lock-free MPSC repair. Canonical Python ECR bases cannot compile or TSan this
# workload. Agent image must not bake pytest or verifier tooling.

FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        clang \
        libclang-rt-18-dev \
        make \
        binutils \
        tmux \
        asciinema \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY ipc_engine /workspace/ipc_engine
