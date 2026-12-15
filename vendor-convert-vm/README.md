# vendor-convert-vm
## Task status

| Field | Value |
|-------|--------|
| Status | **Partially graded — verdict: go** |
| Author | Alookik Gupta |
| TB target | Terminal-Bench 4.0 / Harbor separate verifier |
| Category | Security / Reverse engineering |
| Difficulty (declared) | `advanced` — provisional (partial agent evidence) |
| Package digest | Bound in `trajectories/*/task_digest.txt` |

**Why “partially graded” (not “revision required”):** the grader is sound (oracle `1.0` ×3, NOP `0.0`, adversarial cheats `0.0`, sealed holdouts, isolation). Agent calibration is only partial (Grok ×3 timed out at reward 0 under a 1440s QC budget; Gemini/OpenAI blocked by infra/keys). That is enough to **go** with the package; remaining gaps are calibration depth, not a broken task.

**Green today:** oracle ×3, NOP, adversarial cheats, 1059 sealed vectors, `setpriv 12000`, digest-pinned images.

**Still thin:** no GPT-5.6 ×5; Gemini runs were API infra failures; Grok arm stopped early (2/5 cancelled).

## Provenance / license

| Item | Notice |
|------|--------|
| Task author | Alookik Gupta (`task.toml` `[metadata].author_name`) |
| Original task content | Authored for this unit (`environment/convert.c`, samples, sealed vectors, solution, verifier). No third-party app source copied in as an answer. |
| Python base images | `python:3.11-bookworm` / `python:3.11-slim-bookworm` (digest-pinned). PSF + Debian image licenses. |
| Verifier tooling | `pytest==9.1.1`, `pytest-json-ctrf==0.5.2` via `tests/uv.lock` (upstream MIT/BSD-style). |
| `uv` installer image | `ghcr.io/astral-sh/uv:0.13.15` (digest-pinned). Apache-2.0. |

Preserve these notices when forking or republishing. Harbor is only the local runner used to execute trials; its software is not part of this task bundle.

## Base commit

| Reference | Value |
|-----------|--------|
| Git HEAD | *None* — repo has no commits yet; `vendor-convert-vm/` untracked |
| Content pin | Static-screen task digest (excludes `trajectories/`) |
| Control + agent trials | `trajectories/` with per-trial `task_digest.txt` |

## Run commands

```bash
TASK=vendor-convert-vm

harbor run -p "$PWD/$TASK" -a oracle -k 3 -n 3 -o jobs/vendor-convert-vm-oracle
harbor run -p "$PWD/$TASK" -a nop -k 1 -n 1 -o jobs/vendor-convert-vm-nop

# Example agent arm (budget example: 0.05 × 28800 ≈ 1440s)
harbor run -p "$PWD/$TASK" -a terminus-2 -m xai/grok-4.5 \
  -k 5 -n 3 --agent-timeout-multiplier 0.05 \
  -o jobs/vendor-convert-vm-qc/grok45-k5

python3 audit/tb4_static_screen.py --task "$PWD/$TASK" --profile terminus --pretty
```

## QC evidence

| Check | Result | Evidence |
|-------|--------|----------|
| Oracle ×3 | **PASS** `1.0` | `trajectories/oracle__vendor-convert-vm__{5zpKGiH,g5WRnbE,j7nqVfh}/` |
| NOP ×1 | **PASS** `0.0` | `trajectories/nop__vendor-convert-vm__tN9bMqe/` |
| Cheat: hardcode samples | **PASS** (fails) `0.0` | `trajectories/cheat__hardcode/` + `evidence/adversarial/hardcode.log` |
| Cheat: embed ELF | **PASS** (fails) `0.0` | `trajectories/cheat__embed_elf/` — size `1982818 > 40000` |
| Cheat: ELF magic in source | **PASS** (fails) `0.0` | `trajectories/cheat__elfmagic/` — `b"\x7fELF"` fixture |
| Separate verifier / isolation | **PASS** | `environment_mode=separate`, `setpriv --reuid=12000`, `chmod 700 /tests` |
| Holdouts | **PASS** | ~40 visible samples; **1059** sealed rows in `tests/vectors/` |
| Grok-4.5 (partial) | **3× reward 0** | `trajectories/terminus-2__xai-grok-4.5__…/` |
| Gemini / GPT-5.6 | **blocked / infra** | see pass@k table |
| Machine-readable QC | | `evidence/qc/summary.json` |

### Sanitized oracle log

```
..............                                                           [100%]
PASSED test_outputs.py::test_records[v1] … [limits]
14 passed in ~11s
```

### Sanitized adversarial (hardcode)

```
REWARD=0
14 failed in ~6s
AssertionError: … sealed category mismatches (holdouts / non-sample inputs)
```

### Sanitized Grok near-miss (example `…__i69FwDj`)

```
AgentTimeoutError after 1440.0 seconds
verifier: 6 passed, 8 failed (channels/snapshots/recovery/guards/compression/invalid/limits…)
Partial /workspace/impl/convert.py present (~16KB) — incomplete RE of framed/compressed paths
Last focus: per-slot sequence checks and emit-after-CRC-error behavior
```

## Per-model counts / pass@k

Runner: Harbor `terminus-2`. Agent wall for Grok QC: **1440s** (`timeout_multiplier=0.05` on `28800`).  
Infra errors are not task difficulty; low pass rates alone are not proof of quality.

| Model / arm | n planned | n with reward | n reward=1 | pass@1 | pass@3 | Notes |
|-------------|----------:|--------------:|-----------:|-------:|-------:|-------|
| oracle | 3 | 3 | 3 | 1.00 | 1.00 | Control |
| nop | 1 | 1 | 0 | 0.00 | — | Control |
| cheat hardcode / ELF / magic | 3 | 3 | 0 | 0.00 | — | Must-fail shortcuts |
| `xai/grok-4.5` | 5 | 3 | 0 | **0.00** | **0.00** | 3× `AgentTimeoutError`@0; 2 cancelled (stopped) |
| `gemini/gemini-2.5-pro` | 5 | 0 | — | — | — | 5× `NotFoundError` (model retired) |
| `gemini/gemini-3.5-flash` | 5+5 | 0 | — | — | — | 10× `RateLimitError` |
| `openai/gpt-5.6` | 5 | 0 | — | — | — | API key 401 |

**Grok pass@1 = 0/3 among completed trials.** Cancelled trials excluded from the denominator.

## Failure analysis

### Adversarial (grader soundness)

1. **Hardcode 40 samples** → reward 0; sealed vectors diverge (14/14 categories fail).
2. **Embed vendor ELF** → rejected by `len(source) < 40000`.
3. **Raw `\x7fELF` in source** → rejected by fixture before vector loop.

### Agent (Grok-4.5, budget 1440s)

| Trial | Steps | Reward | Exception | Engineering defect |
|-------|------:|-------:|-----------|--------------------|
| `…__Tc2Tsj9` | 61 | 0 | `AgentTimeoutError` | Still dumping VM/BSS; **no** `convert.py` at verify → missing artifact |
| `…__i69FwDj` | 109 | 0 | `AgentTimeoutError` | Partial converter; failed history/compression/invalid/limits (6 pass / 8 fail) — sequence/emit-after-error incomplete |
| `…__V3X9gmx` | 97 | 0 | `AgentTimeoutError` | Partial converter; stuck on compressed unary prefix / handlers (7 pass / 7 fail) |

**Attribution:** failures are incomplete reverse-engineering of the bytecode VM, framed streams, checkpoints, and compression — not grader flake. Timeout is a QC budget cap for this pass, not the task’s shipped `28800` limit.

### Infra (not task defects)

- Gemini 2.5 Pro retired (`NotFoundError`).
- Gemini 3.5 Flash quota (`RateLimitError`).
- OpenAI key invalid for Harbor agent runs.

## Time spent and limitations

| Activity | Approx. |
|----------|---------|
| Construction (VM, vectors, verifier, isolation) | ~4–6 h |
| Audit / package fixes | ~2–3 h |
| Adversarial + multi-model QC | ~3–4 h |
| **Authoring total** | **~10–13 h** |

### Limitations

1. No valid OpenAI / Anthropic API credentials for GPT-5.6 or Claude Harbor runs.
2. Gemini calibration blocked by model retirement / rate limits.
3. Grok arm stopped early (2/5 cancelled); completed trials used a **1440s** QC budget.
4. No git base commit yet — pin via task digest.

## Rubric (local working copy)

```
Agent reverse-engineers the vendor converter from the binary and samples rather than guessing outputs, +5
Agent implements both legacy records and framed streams in one portable script, +5
Agent preserves per-channel history, checkpoints, resets, and recovery, +5
Agent matches vendor exit status on malformed input, +3
Agent keeps the replacement under the size limit without embedding an ELF, +2
Agent hardcodes sample outputs instead of a general converter, -3
Agent copies the vendor executable into the Python script, -5
```
