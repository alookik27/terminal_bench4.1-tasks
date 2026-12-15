#!/bin/bash

set -uo pipefail

mkdir -p /logs/verifier /workspace/impl
echo 0 > /logs/verifier/reward.txt
chmod 700 /logs/verifier /tests
chmod 755 /workspace/impl || true
chmod 644 /workspace/impl/convert.py 2>/dev/null || true

if [ "${PWD:-/}" = "/" ]; then
    echo "Error: No working directory set. Please set a WORKDIR in your Dockerfile before running this script."
    echo 0 > /logs/verifier/reward.txt
    exit 0
fi

export PYTHONNOUSERSITE=1
rc=1
/opt/verifier/.venv/bin/python3 -m pytest \
    --ctrf /logs/verifier/ctrf.json \
    --rootdir=/tests \
    --confcutdir=/tests \
    -p no:cacheprovider \
    -q /tests/test_outputs.py -rA
rc=$?

if [ "$rc" -eq 0 ]; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi

exit 0
