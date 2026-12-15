#!/bin/sh

set -eu
install -D -m 644 "$(dirname "$0")/convert.py" /workspace/impl/convert.py
