
| Task | Path | Category | Language | Declared difficulty |
|------|------|----------|----------|---------------------|
| [vendor-convert-vm](vendor-convert-vm/) | `vendor-convert-vm/` | Security / Reverse engineering | Python | advanced |
| [mpsc-ring-ordering](mpsc-ring-ordering/) | `mpsc-ring-ordering/` | Software / Systems | C++ | advanced |

Per-task QC status, trajectories, and run commands live in each folder’s `README.md`.

---

## vendor-convert-vm

### What it is

A **reverse-engineering** task. The agent gets a compiled vendor converter (`/workspace/vendor/convert`) and a small set of sample inputs/outputs. The original source is gone. The job is to recover behavior as a portable Python script.

### What the agent must deliver

- Single script: `/workspace/impl/convert.py`
- Byte-identical stdout and exit status vs the vendor binary on every input (including malformed frames)
- History-dependent behavior: channels, checkpoints, resets, recovery, compression paths
- Constraints: Python 3.11 stdlib only at deploy time; script &lt; 40KB; no embedded ELF

### How it is graded

The verifier (separate container) re-runs the script on **sealed hex vectors** held out from the agent image. Hardcoding the visible samples fails. Size and ELF-magic guards block “ship the binary inside the `.py`” cheats.

### Why it is hard

The same payload converts differently depending on earlier frames, checkpoint restores, and channel state. A late validation failure must roll back tentative decoder/VM updates without dropping already-accepted output. Difficulty is the protocol and bytecode VM, not the sandbox.

---

## mpsc-ring-ordering

### What it is

A **lock-free concurrency** task. The agent gets a broken bounded multi-producer single-consumer queue in `/workspace/ipc_engine/queue.hpp`. Under contention and wraparound it drops and corrupts messages. The job is to repair `try_push` / `try_pop` so the queue is correct and stays lock-free.

### What the agent must deliver

- Fixed header only: `/workspace/ipc_engine/queue.hpp`
- Every successful push popped exactly once; per-producer FIFO order
- Correct for every power-of-two capacity `N >= 2` through many wraparounds
- No mutexes / condition variables / lock-like `atomic_flag` waits; stdlib headers only

### How it is graded

The verifier compiles the agent’s header against a **sealed harness** (not the agent’s bench copy) under uid `12000`. Suite covers integrity, order, tiny-ring wraparound, a held-out **pressure** shape (8 producers on N=2), ThreadSanitizer cleanliness, and a token ban on blocking primitives. Every test starts with `require_working_queue` so a broken queue fails the full suite.

### Why it is hard

The ring uses a **ticket/turn** gate (not the public Vyukov sequence recipe). Planted defects interact: wrong init, turn compared to a masked index, publish-before-write, consumer cursor advanced before the copy, and wrong recycle (`2*(t+1)` vs `2*(t+N)`). Partial fixes still fail wraparound, pressure, or TSan. The instruction states outcomes only — no memory-order or layout checklist.

---

## Shared layout

```
<task>/
  instruction.md      # agent-facing prompt
  task.toml           # Harbor metadata + resources
  environment/        # agent image (Dockerfile + fixtures)
  solution/           # oracle
  tests/              # separate verifier image + suite
  trajectories/       # packaged oracle / NOP / agent / cheat evidence
  rubric.txt          # local rubric working copy
  README.md           # QC status for that task
```

## Quick local checks

```bash
# vendor-convert-vm
harbor run -p "$PWD/vendor-convert-vm" -a oracle -k 3 -n 3
harbor run -p "$PWD/vendor-convert-vm" -a nop -k 1 -n 1

# mpsc-ring-ordering
harbor run -p "$PWD/mpsc-ring-ordering" -a oracle -k 3 -n 3
harbor run -p "$PWD/mpsc-ring-ordering" -a nop -k 1 -n 1

python3.13 audit/tb4_static_screen.py --task "$PWD/vendor-convert-vm" --profile terminus --pretty
python3.13 audit/tb4_static_screen.py --task "$PWD/mpsc-ring-ordering" --profile terminus --pretty
```
