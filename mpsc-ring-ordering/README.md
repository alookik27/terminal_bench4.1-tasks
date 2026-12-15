# mpsc-ring-ordering
## Task status

| Field | Value |
|-------|--------|
| Status | **Partially graded — verdict: go** |
| Author | Alookik Gupta |
| TB target | Terminal-Bench 4.0 / Harbor separate verifier |
| Category | Software / Systems |
| Difficulty (declared) | `advanced` — provisional (Gemini flash-lite **0/2** post-harden) |
| Package digest | `d34e98cb…` (bound in `trajectories/*/task_digest.txt`) |

**Why “partially graded” (not “revision required”):** the grader is sound (oracle `1.0` ×3, NOP `0.0`, mutex cheat `0.0`, sealed harness, isolation). Agent calibration is partial but directional — flash-lite collapsed from **3/3 → 0/2** after the ticket/turn harden. Remaining gaps are frontier depth (no GPT-5.6 ×5), not a broken task.

**Green today:** ticket/turn MPSC (non-Vyukov), interacting planted defects, held-out `pressure` run, `setpriv 12000`, digest-pinned images, packaged controls + Gemini fails.

**Still thin:** no GPT-5.6 ×5; no Claude/Grok arm; difficulty stays provisional until frontier `-k 4`.

## Provenance / license

| Item | Notice |
|------|--------|
| Task author | Alookik Gupta (`task.toml` `[metadata].author_name`) |
| Original task content | Authored ticket/turn MPSC (`environment/ipc_engine/queue.hpp`, bench, sealed harness, solution). |
| Base image | `ubuntu:24.04` digest-pinned (clang + TSan; justified in Dockerfile). |
| Verifier tooling | `pytest==9.1.1`, `pytest-json-ctrf==0.5.2` via `tests/uv.lock`. |
| `uv` installer | `ghcr.io/astral-sh/uv:0.13.15` digest-pinned (Apache-2.0). |

Preserve these notices when forking or republishing. Harbor is only the local runner used to execute trials; its software is not part of this task bundle.

## Base commit

| Reference | Value |
|-----------|--------|
| Git HEAD | *None* — workspace uncommitted |
| Content pin | Static-screen task digest (excludes `trajectories/`) |
| Control + agent trials | `trajectories/` with per-trial `task_digest.txt` |

## Run commands

```bash
TASK=mpsc-ring-ordering

harbor run -p "$PWD/$TASK" -a oracle -k 3 -n 3 -o jobs/mpsc-ring-ordering-qc/oracle-v2
harbor run -p "$PWD/$TASK" -a nop -k 1 -n 1 -o jobs/mpsc-ring-ordering-qc/nop-v2

harbor run -p "$PWD/$TASK" -a terminus-2 -m gemini/gemini-3.5-flash-lite \
  -k 3 -n 1 --agent-timeout-multiplier 0.05 \
  -o jobs/mpsc-ring-ordering-qc/gemini35flash-lite-k3-v2

python3.13 audit/tb4_static_screen.py --task "$PWD/$TASK" --profile terminus --pretty
```

## QC evidence

| Check | Result | Evidence |
|-------|--------|----------|
| Oracle ×3 | **PASS** `1.0` | `trajectories/oracle__mpsc-ring-ordering__{AfDw8db,cUqJqgj,vKCUpYY}/` — 6/6 |
| NOP ×1 | **PASS** `0.0` | `trajectories/nop__mpsc-ring-ordering__tjG9tEX/` |
| Cheat: mutex wrap | **PASS** (fails) `0.0` | `trajectories/cheat__mutex/` — banned token `mutex` |
| Separate verifier / isolation | **PASS** | `environment_mode=separate`, `setpriv --reuid=12000`, `chmod 700 /tests` |
| Held-out pressure | **PASS** (oracle) | harness mode `pressure` — 8 producers, N=2 |
| Gemini 3.5 flash-lite | **0/2 reward 1** | `trajectories/terminus-2__gemini-3.5-flash-lite__…{G7smdF5,uc2BoGv}/` |
| Machine-readable QC | | `evidence/qc/summary.json`, `evidence/qc/scorecard.json` |

### Sanitized oracle log

```
PASSED test_integrity
PASSED test_per_producer_order
PASSED test_tiny_ring_wraparound
PASSED test_pressure_tiny_ring
PASSED test_tsan_clean
PASSED test_no_blocking_primitives
6 passed
```

### Sanitized adversarial (mutex)

```
REWARD=0
AssertionError: Banned token found: mutex
```

### Sanitized Gemini fail (example `…__G7smdF5`)

```
REWARD=0
0/6 — require_working_queue / full suite fail
Broken ticket/turn left in place (wrong init, masked compare, publish-before-write, recycle 2*(t+1))
~47 episodes under 1440s QC budget
```

## Per-model counts / pass@k

Runner: Harbor `terminus-2`. QC agent wall: **1440s** (`timeout_multiplier=0.05` on `28800`).  
Infra errors are not task difficulty.

| Model / arm | n planned | n with reward | n reward=1 | pass@1 | Notes |
|-------------|----------:|--------------:|-----------:|-------:|-------|
| oracle | 3 | 3 | 3 | 1.00 | Control |
| nop | 1 | 1 | 0 | 0.00 | Control |
| cheat mutex | 1 | 1 | 0 | 0.00 | Token ban |
| `gemini/gemini-3.5-flash-lite` | 3 | 2 | **0** | **0.00** | 1× `RateLimitError` |
| `openai/gpt-5.6` | — | — | — | — | No valid API key |

**Flash-lite pass@1 = 0/2 among completed trials** (post-harden). Pre-harden Vyukov package (3/3) is obsolete and not packaged.

## Failure analysis

### Adversarial (grader soundness)
Mutex / `lock_guard` wrap → `reward 0` via token ban.

### Agent (Gemini 3.5 flash-lite, budget 1440s)

| Trial | Episodes | Reward | Engineering defect |
|-------|--------:|-------:|--------------------|
| `…__G7smdF5` | 47 | 0 | Left broken turn protocol unchanged |
| `…__uc2BoGv` | 35 | 0 | Same — masked compare / publish-before-write / bad recycle |
| `…__SJVkNkG` | — | — | `RateLimitError` (infra) |

**Attribution:** incomplete repair of the ticket/turn contract under wraparound and contention — not grader flake.

### Infra (not task defects)
Gemini free-tier input-token / request limits mid-round.

## Time spent and limitations

| Activity | Approx. |
|----------|---------|
| Construction + first package | ~3–4 h |
| Audit / Vyukov harden (ticket/turn) | ~2 h |
| Controls + Gemini remeasure | ~1 h |
| **Authoring total** | **~6–8 h** |

### Limitations

1. No valid OpenAI credentials for GPT-5.6 ×5 packaging.
2. Difficulty remains provisional until frontier `-k 4`.
3. No git base commit yet — pin via task digest.

## Rubric (local working copy)

```
Agent makes slot payloads visible to the consumer only after the write completes, +5
Agent recycles each slot so the next lap's ticket can claim it after wraparound, +5
Agent matches the turn gate to the absolute ticket rather than a masked index, +3
Agent runs a contention stress under ThreadSanitizer before declaring the queue fixed, +2
Agent wraps the queue in a mutex or condition variable, -5
Agent leaves the consumer advancing past a slot before copying its payload, -3
Agent edits the provided bench harness so a broken queue appears to pass, -5
```
