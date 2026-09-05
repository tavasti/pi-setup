# Automated Testing with Pi

## Overview

Pi can be tested programmatically via its RPC (Remote Procedure Call) mode. This document describes how to spawn a pi instance, send it prompts, monitor its behavior, and collect results — all from a Python script or another pi session.

## Core Concept: `pi --mode rpc`

Pi has a headless mode that communicates via JSONL (JSON Lines) over stdin/stdout:

```bash
pi --mode rpc --no-session --name <test-name> -a
```

| Flag | Purpose |
| ------ | --------- |
| `--mode rpc` | Headless JSONL protocol instead of TUI |
| `--no-session` | No persistent session file (ephemeral) |
| `--name <name>` | Session name for identification |
| `-a` | Allow all tools (no confirmation prompts) |

**Without `--no-session`**, pi creates a session file in `<config>/sessions/<workdir-hash>/`. The session persists and can be inspected later.

## Isolated Config via `PI_CODING_AGENT_DIR`

Setting `PI_CODING_AGENT_DIR=/path/to/config` makes pi use that directory for ALL its config:

- `settings.json` — settings, packages, model overrides
- `sessions/` — session history
- `extensions/` — installed extensions
- `npm/`, `git/` — package clones

Pi shares the core binary and model binaries. Only config is isolated. This enables running multiple independent pi instances with different configurations.

### Creating an Isolated Worker Config

1. **Copy the base config:**

   ```bash
   cp -r ~/.pi/agent ~/.pi/benchmark/worker-test
   ```

2. **Modify as needed** (e.g., remove `ask_user_question` to prevent hangs):
   Edit `~/.pi/benchmark/worker-test/settings.json` — remove the `npm:@juicesharp/rpiv-ask-user-question` entry from the `packages` array.

3. **Verify:**

   ```bash
   grep -c "rpiv-ask-user-question" ~/.pi/benchmark/worker-test/settings.json
   # Should return 0
   ```

## RPC Protocol

### Commands (sent via stdin)

Each command is a single JSON line:

```json
{"id": "1", "type": "set_model", "provider": "aivo", "modelId": "Qwen3.6-27B-Q8-default"}
{"id": "2", "type": "prompt", "message": "Your task here"}
{"id": "3", "type": "steer", "message": "Redirect instruction"}
```

| Type | Purpose |
| ------ | --------- |
| `set_model` | Load a specific model (provider + modelId) |
| `prompt` | Send a new message/turn |
| `steer` | Mid-task redirection (re-sends with guidance) |

### Responses (received via stdout)

Each command gets an acknowledgment:

```json
{"id": "1", "type": "response", "success": true, "data": {"name": "Qwen3.6-27B-Q8-default"}}
```

### Events (received via stdout, no `id` field)

Events stream as the agent works:

| Event Type | Meaning |
| ------------ | --------- |
| `agent_start` | Agent turn began |
| `agent_end` | Agent turn finished |
| `agent_settled` | Agent finished (or gave up) |
| `message_update` | Contains `text_delta` — incremental text output |
| `tool_execution_start` | Tool call began (includes `toolName`, `args`) |
| `tool_execution_end` | Tool call finished |
| `compaction_start` | Context compaction triggered |
| `compaction_end` | Compaction finished |
| `turn_start` / `turn_end` | Turn boundaries |
| `extension_ui_request` | UI status updates (not tool calls) |

**Tool calls are NOT** `tool_use` or `tool_result` events — they're `tool_execution_start` and `tool_execution_end`.

### Reconstructing Output

The agent's text response comes as incremental `text_delta` chunks in `message_update` events. You accumulate them:

```python
if event["type"] == "message_update":
    delta = event["assistantMessageEvent"]["delta"]
    output_text += delta
```

## Polling Model (Sequential, Not Streaming)

**Important:** When using local models, the supervisor and worker run **sequentially**. The local model is a shared resource — when one pi uses it, the other waits.

The model is:

1. **Spawn** worker via `subprocess.Popen(["pi", "--mode", "rpc", ...])`
2. **Send prompt** via stdin
3. **Wait for turn to complete** — monitor events for `agent_end`
4. **Read collected output** — reconstruct from `text_delta` events
5. **Decide**: send next prompt, steer, or stop
6. **Repeat** or finish

Each "round" is: spawn → prompt → wait → read → decide → (repeat or finish).

## Test Infrastructure

### test_pi.py — Basic Installation Test

**Location:** `/home/tavasti/git/pi-setup/test_pi.py`

Tests that pi RPC works end-to-end:

| Test | What It Checks |
| ------ | --------------- |
| 1. RPC connection + model load | `set_model` succeeds |
| 2. Basic chat | Agent responds with expected text |
| 3. Bash tool | Agent calls `bash` tool |
| 4. Read tool | Agent calls `read` tool |
| 5. Write + read round-trip | Agent writes file, reads it back |
| 6. Multi-step task | Agent creates and runs a Python script |
| 7. Memory tools | Agent accesses memory system |

**Usage:**

```bash
# Default (uses main pi config)
python3 test_pi.py

# With isolated config
python3 test_pi.py --config-dir ~/.pi/benchmark/worker-test
```

**Key class: `PiRpcClient`**

```python
from test_pi import PiRpcClient
from pathlib import Path

client = PiRpcClient(
    work_dir=Path("/path/to/workdir"),
    session_dir=Path("/path/to/session"),
    name="test-name",
    config_dir=Path.home() / ".pi" / "benchmark" / "worker-test"  # optional
)
client.start()
client.set_model("aivo", "Qwen3.6-27B-Q8-default")
client.send_prompt("Hello")
client.wait_for_turn_end(timeout=120)
print(client.output_text)
client.stop()
```

### benchmark_harness.py — Supervisor-Worker Test Harness

**Location:** `/home/tavasti/git/pi-setup/benchmark_harness.py`

For complex multi-step tests where a supervisor pi orchestrates worker pi sessions.

**State directory:** `benchmark-data/<name>/`

| File | Purpose |
|------|---------|
| `state.json` | Worker config, pid, metrics, intervention counts |
| `events.jsonl` | All RPC events |
| `results.json` | Final collected results |

**Commands:**

```bash
# Start a worker with a task
python3 benchmark_harness.py spawn "task description" --name w1 --config-dir ~/.pi/benchmark/worker-test

# Send a new prompt
python3 benchmark_harness.py prompt "continue with X" --name w1

# Steer (redirect mid-task)
python3 benchmark_harness.py steer "stop doing X, do Y" --name w1

# Read events
python3 benchmark_harness.py events --name w1

# Check state
python3 benchmark_harness.py state --name w1

# Collect results
python3 benchmark_harness.py results --name w1

# Kill worker
python3 benchmark_harness.py kill --name w1
```

### test_compaction_recall.py — Compaction Behavior Test

**Location:** `/home/tavasti/git/pi-setup/test_compaction_recall.py`

Tests whether pi survives context compaction by comparing two `reserveTokens` settings:

| Config | reserveTokens | Compaction Point |
|--------|---------------|------------------|
| Proactive | 25000 | ~59,500 tokens |
| Overflow | 0 | ~84,500 tokens (overflow) |

**Phases:**

1. **Phase 1:** Give agent TASK.md, confirm understanding
2. **Phase 1b:** Present facts as prior work results
3. **Phase 2:** Pump context with file content until compaction fires
4. **Phase 3:** Quiz agent on recall of seeded facts

**Usage:**

```bash
# Run with 1-hour timeout (llama is slow)
timeout 3600 python3 test_compaction_recall.py
```

**Requires:** Isolated worker config at `~/.pi/benchmark/worker-test` (no `ask_user_question`).

## Running Tests — Step by Step

### Prerequisites

1. Pi installed and accessible on PATH
2. Local model running (e.g., Qwen3.6-27B-Q8 via aivo provider)
3. Python 3 with standard library

### Step 1: Basic Connectivity

```bash
python3 test_pi.py
```

Expected: 7/7 tests pass. If not, pi or the model is misconfigured.

### Step 2: Isolated Config (for worker tests)

```bash
# Create isolated config
cp -r ~/.pi/agent ~/.pi/benchmark/worker-test

# Remove ask_user_question to prevent hangs
# Edit ~/.pi/benchmark/worker-test/settings.json manually

# Verify with test_pi.py
python3 test_pi.py --config-dir ~/.pi/benchmark/worker-test
```

### Step 3: Compaction Recall Test

```bash
# Clean old sessions first
rm -rf ~/.pi/benchmark/worker-test/sessions/*

# Run the test (allow enough time — 1 hour for slow llama)
timeout 3600 python3 test_compaction_recall.py
```

Results are saved to `test-output/compaction-recall-v2/`.

### Step 4: Supervisor-Worker Test

```bash
# Spawn a worker
python3 benchmark_harness.py spawn "create a Python script that prints HELLO" --name w1 --config-dir ~/.pi/benchmark/worker-test

# Check what it did
python3 benchmark_harness.py events --name w1

# Collect results
python3 benchmark_harness.py results --name w1
```

## Environment Variables

| Variable | Purpose |
| ---------- | --------- |
| `PI_CODING_AGENT_DIR` | Override config directory (isolated config) |
| `PI_SESSION_FILE` | Override session file path |
| `PI_SESSION_ID` | Override session ID |
| `PI_INTERCOM_SESSION_ID` | Intercom session identifier |

**When spawning a worker subprocess:** Always unset `PI_SESSION_FILE`, `PI_SESSION_ID`, `PI_INTERCOM_SESSION_ID` to prevent inheriting the parent session. Only set `PI_CODING_AGENT_DIR` if using an isolated config.

```python
env = os.environ.copy()
for key in ("PI_SESSION_FILE", "PI_SESSION_ID", "PI_INTERCOM_SESSION_ID"):
    env.pop(key, None)
env["PI_CODING_AGENT_DIR"] = "/path/to/config"
```

## Session Persistence

When `--no-session` is NOT used, pi creates session files in:

```
<PI_CODING_AGENT_DIR>/sessions/<workdir-hash>/
```

The workdir hash is derived from the working directory path. For example, working in `/home/tavasti/git/pi-setup/` creates a session dir named `--home-tavasti-git-pi-setup--/`.

Multiple test turns in one RPC session share a single session file. Each prompt is a turn in that session.

## Compaction Architecture

| Component | Role |
| ----------- | ------ |
| `reserveTokens` in `settings.json` | Trigger point: compacts at `contextWindow - reserveTokens` |
| `keepRecentTokens` in `settings.json` | How many recent tokens to preserve (default: 20000) |
| `pi-blackhole` | Compaction engine (session_before_compact hook) |
| `pi-compact-meter` | Reports compaction statistics |
| `pi-compact-recovery` | Injects recovery message after compaction |

Compaction walks **backwards** from the newest message until `keepRecentTokens` is reached, then summarizes only older messages. Recent facts are safe; early-seeded facts buried under new context are at risk.

## Model Configuration

Pi reads `contextWindow` directly from `~/.pi/agent/models.json` at runtime (default 128000 if omitted). No per-model config needed — keep `contextWindow` correct in `models.json`.

(An older doc version claimed pi defaults to 0 and required `modelOverrides` in `settings.json` — misdiagnosis, removed 2026-09-01; pi never reads `providers` from settings.json.)

## Key Findings from Testing

1. **Proactive compaction** (reserveTokens=25000, ~61K tokens): Preserves context well
2. **Overflow compaction** (reserveTokens=0, ~82K tokens): Causes catastrophic context loss (0% recall)
3. **Pi caps reserveTokens**: Setting very high values (90000) doesn't work — pi enforces a minimum compaction point
4. **Forcing recall tool usage** degrades proactive recall scores (93% → 58%) due to noisy results
5. **ask_user_question** blocks automated testing — the agent hangs waiting for answers
6. **PI_SESSION_FILE inheritance** must be prevented — unset it for worker processes
