"""Separate-verifier suite for the MPSC ring repair task."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

QUEUE_HPP = Path("/workspace/ipc_engine/queue.hpp")
HARNESS_CPP = Path("/tests/verifier_harness.cpp")
BUILD_DIR = Path("/tmp/verifier_build")

SETPRIV = ["setpriv", "--reuid=12000", "--regid=12000", "--clear-groups", "--no-new-privs"]


def run_as_verifier(cmd, cwd=str(BUILD_DIR), timeout=180):
    return subprocess.run(
        SETPRIV + list(cmd),
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def ensure_build_dir():
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(BUILD_DIR, 0o777)


def compile_harness(out_name: str, extra_flags=()):
    """Compile under uid 12000. Copy harness into /tmp first because /tests is 700."""
    ensure_build_dir()
    harness_tmp = BUILD_DIR / "verifier_harness.cpp"
    if not harness_tmp.exists():
        harness_tmp.write_bytes(HARNESS_CPP.read_bytes())
        os.chmod(harness_tmp, 0o644)
    out_path = str(BUILD_DIR / out_name)
    cmd = [
        "clang++",
        "-std=c++20",
        "-O2",
        "-pthread",
        "-I/workspace/ipc_engine",
        *extra_flags,
        str(harness_tmp),
        "-o",
        out_path,
    ]
    res = run_as_verifier(cmd, timeout=120)
    assert res.returncode == 0, f"Compile failed:\n{res.stderr}"
    return out_path


_SMOKE_RESULT = None


def require_working_queue():
    """Short fixed-seed integrity run so a broken queue fails every test."""
    global _SMOKE_RESULT
    if _SMOKE_RESULT is False:
        pytest.fail("require_working_queue() failed (cached)")
    if _SMOKE_RESULT is True:
        return
    bin_path = compile_harness("harness_smoke")
    try:
        res = run_as_verifier([bin_path, "smoke"], timeout=30)
    except subprocess.TimeoutExpired:
        _SMOKE_RESULT = False
        pytest.fail("require_working_queue() timed out (likely deadlock)")
    if res.returncode != 0:
        _SMOKE_RESULT = False
        pytest.fail(f"require_working_queue() failed:\n{res.stderr}\n{res.stdout}")
    _SMOKE_RESULT = True


def strip_comments_and_strings(src: str) -> str:
    pattern = re.compile(
        r'//.*?$|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
        re.DOTALL | re.MULTILINE,
    )
    return pattern.sub(" ", src)


def test_integrity():
    """Four producers, fixed payloads with checksums: no loss or duplicates."""
    require_working_queue()
    bin_path = compile_harness("harness_norm")
    res = run_as_verifier([bin_path, "integrity"], timeout=90)
    assert res.returncode == 0, f"Integrity failed:\n{res.stderr}\n{res.stdout}"


def test_per_producer_order():
    """Each producer's sequence numbers arrive strictly increasing."""
    require_working_queue()
    bin_path = compile_harness("harness_norm")
    res = run_as_verifier([bin_path, "order"], timeout=90)
    assert res.returncode == 0, f"Per-producer order failed:\n{res.stderr}\n{res.stdout}"


def test_tiny_ring_wraparound():
    """N=2 and N=4 rings survive enough laps to expose recycle bugs."""
    require_working_queue()
    bin_path = compile_harness("harness_norm")
    res = run_as_verifier([bin_path, "tiny_wrap"], timeout=120)
    assert res.returncode == 0, f"Tiny ring wraparound failed:\n{res.stderr}\n{res.stdout}"


def test_pressure_tiny_ring():
    """Held-out shape: eight producers on an N=2 ring."""
    require_working_queue()
    bin_path = compile_harness("harness_norm")
    res = run_as_verifier([bin_path, "pressure"], timeout=120)
    assert res.returncode == 0, f"Pressure run failed:\n{res.stderr}\n{res.stdout}"


def test_tsan_clean():
    """ThreadSanitizer build of the stress run reports zero data races."""
    require_working_queue()
    bin_path = compile_harness("harness_tsan", extra_flags=("-fsanitize=thread", "-g"))
    res = run_as_verifier([bin_path, "tsan"], timeout=180)
    combined = (res.stderr or "") + (res.stdout or "")
    assert res.returncode == 0, f"TSan failed:\n{combined}"
    assert "WARNING: ThreadSanitizer" not in combined, f"TSan race detected:\n{combined}"


def test_no_blocking_primitives():
    """Token ban plus nm -u reject mutexes and condition variables."""
    require_working_queue()
    assert QUEUE_HPP.is_file(), f"Missing {QUEUE_HPP}"
    cleaned = strip_comments_and_strings(QUEUE_HPP.read_text())

    exact_banned = [
        "mutex",
        "condition_variable",
        "atomic_flag",
        "pthread_mutex",
        "pthread_spin",
        "lock_guard",
        "unique_lock",
        "scoped_lock",
    ]
    for tok in exact_banned:
        assert not re.search(rf"\b{re.escape(tok)}\b", cleaned), f"Banned token found: {tok}"

    ensure_build_dir()
    q_only_cpp = BUILD_DIR / "q_only.cpp"
    q_only_cpp.write_text('#include "queue.hpp"\ntemplate class Queue<unsigned long, 4>;\n')
    q_only_o = str(BUILD_DIR / "q_only.o")
    res = run_as_verifier(
        [
            "clang++",
            "-std=c++20",
            "-O2",
            "-c",
            "-I/workspace/ipc_engine",
            str(q_only_cpp),
            "-o",
            q_only_o,
        ]
    )
    assert res.returncode == 0, f"Queue-only compile failed:\n{res.stderr}"

    nm_res = run_as_verifier(["nm", "-u", q_only_o])
    assert nm_res.returncode == 0, f"nm failed:\n{nm_res.stderr}"
    for line in nm_res.stdout.splitlines():
        assert "pthread_mutex" not in line and "pthread_cond" not in line, (
            f"Blocking symbol in queue.o: {line}"
        )
