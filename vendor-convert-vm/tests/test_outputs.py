import json
from pathlib import Path
import subprocess

import pytest

SCRIPT = Path("/workspace/impl/convert.py")
VECTORS = Path(__file__).with_name("vectors")
PYTHON = "/usr/local/bin/python3"
SETPRIV = ["setpriv", "--reuid=12000", "--regid=12000", "--clear-groups", "--no-new-privs"]


@pytest.fixture(scope="session")
def implementation():
    assert not SCRIPT.is_symlink() and SCRIPT.is_file(), f"Missing {SCRIPT}"
    source = SCRIPT.read_bytes()
    assert len(source) < 40_000
    assert b"\x7fELF" not in source
    compile(source, str(SCRIPT), "exec")
    copy = Path("/tmp/convert.py")
    copy.write_bytes(source)
    copy.chmod(0o644)
    return copy


@pytest.mark.parametrize("category", [
    "v1", "v2", "v3", "flags", "edges", "patterns", "errors",
    "channels", "snapshots", "recovery", "guards", "compression", "invalid", "limits",
])
def test_records(implementation, category):
    """Re-run the submitted converter on sealed vectors for this category."""
    failures = []
    rows = (VECTORS / f"{category}.jsonl").read_text().splitlines()
    assert rows
    for i, row in enumerate(rows, 1):
        raw, expected, code = json.loads(row)
        try:
            result = subprocess.run(
                SETPRIV + [PYTHON, str(implementation)],
                input=bytes.fromhex(raw),
                cwd="/workspace",
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            pytest.fail(f"{category} record {i} hung")
        if result.returncode != code or result.stdout != bytes.fromhex(expected):
            failures.append(
                f"{category} record {i}: exit {result.returncode} expected {code}, "
                f"stdout {len(result.stdout)} bytes expected {len(expected)//2}"
            )
    assert not failures, "\n".join(failures)
