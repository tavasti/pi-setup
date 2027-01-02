# Pi Setup Checklist

Headless Pi setup — subagent orchestration, SDD workflow via [pi-sdd-kit](https://github.com/felipefontoura/pi-sdd-kit), compaction via pi-blackhole, and review guardrails.

This document should contain all the steps needed to update pi installation to desired state. It also contain removed extensions, so that installation that have been done with earlier version of this project will get updated to desired state.

## Prerequisites

**Node.js ≥ 22.19.0 and npm are required** by the managed Pi installer. `install.py` ensures them in its Prerequisites phase, before running the installer: if Node is missing it downloads the standalone Node 22.x tarball to `~/.local/share/pi-node` (no sudo, checksum-verified); if an existing Node is too old it asks what to do — install standalone alongside (recommended), abort, or upgrade in place. Use `python3 install.py --install-node-standalone` to skip the prompt. Distro `apt` Node (e.g. 20.x on Debian/Devuan) is below the floor, so do not rely on it.

**Pi must be a managed installation** (pi ≥ 1.11). npm-global installs do not pin their dependencies and print a migration warning. If `~/.pi/agent/install/managed-install.json` is missing, migrate first:

```bash
curl -fsSL https://pi.dev/install.sh | sh
# The installer detects the legacy npm pi, removes it, and installs pinned deps.
# Launcher lands in ~/.pi/agent/bin/pi — ensure that dir is on PATH.
```

`install.py` runs this automatically and **non-interactively**: it wraps the installer in `setsid` (the installer's prompts all check for `/dev/tty`; without a controlling terminal it takes the default action — migrate or install — and skips the PATH and "start pi now?" prompts). Because that PATH prompt never fires, `phase_ensure_path()` persists PATH itself: it symlinks `~/.local/bin/pi` → `~/.pi/agent/bin/pi` and appends a guarded `case $PATH in ... *) PATH=<dir>:${PATH};; esac` block (absolute path) for `~/.local/bin` only, to `~/.bashrc` and `~/.profile` (and `~/.zshrc` when present). `~/.pi/agent/bin` is redundant via the symlink, and the pi launcher prepends a standalone Node bin itself, so neither needs a profile block. The `case` guard makes re-sourcing a profile a no-op instead of duplicating entries, and a hand-written guard for the same dir is detected and not duplicated. Open a new shell afterwards. `verify.py` fails if `pi` is not resolvable via PATH. On systems without `setsid` (macOS) the installer stays interactive; press Enter to accept the default action.

Then run `pi update` — extensions need a recent pi version (compat exports).

## Uninstall Old Packages

Remove packages not in the current stack:

```bash
# Packages removed — no longer used
pi uninstall npm:@latent-variable/pi-auto-continue
pi uninstall npm:pi-continue
pi uninstall npm:pi-goal-pro
pi uninstall npm:pi-memory
pi uninstall npm:gentle-pi
pi uninstall npm:gentle-engram
pi uninstall npm:pi-mcp-adapter

# Old loop-police replaced by fork
pi uninstall git:github.com/sebaxzero/pi-loop-police.git

# Old model-aware compaction replaced by pi-compact-meter
pi uninstall npm:pi-model-aware-compaction

# pi-compact-trigger replaced by pi-compact-meter (Pi's reserveTokens handles triggering)
pi uninstall git:github.com/tavasti/pi-compact-trigger

# pi-session-logger removed — redundant with Pi's built-in session logs (.jsonl)
# Pi's logs are more complete (no truncation) and live outside project root
pi uninstall git:github.com/tavasti/pi-session-logger

# pi-mcp-extension removed — replaced by pi's built-in MCP extension (builtin:mcp, pi >= 1.11)
pi uninstall npm:pi-mcp-extension
```

Also remove them from `~/.pi/agent/settings.json` if still listed:

- `npm:@latent-variable/pi-auto-continue`
- `npm:pi-continue`
- `npm:pi-goal-pro`
- `npm:pi-memory`
- `npm:gentle-pi`
- `npm:gentle-engram`
- `npm:pi-mcp-adapter`
- `git:github.com/sebaxzero/pi-loop-police.git`
- `npm:pi-model-aware-compaction`
- `git:github.com/tavasti/pi-compact-trigger`
- `git:github.com/tavasti/pi-session-logger`
- `npm:pi-mcp-extension`

### Remove db0 (replaced by pi-memory, now replaced by pi-blackhole memory)

If you previously installed db0, remove it:

```bash
rm -rf ~/.pi/agent/extensions/db0
rm -f ~/.pi/agent/extensions/db0.sqlite ~/.pi/agent/db0.sqlite
```

Also remove any `db0` entry from `~/.pi/agent/settings.json` packages array if present.

### Remove summarize.ts (dead code)

`summarize.ts` was hardcoded to `openai/gpt-5.2` — requires an external API and pays per call. Functionally identical to just typing "summarize" to the agent.

```bash
rm -f ~/.pi/agent/extensions/summarize.ts
```

### Remove plan-mode extension

Replaced by subagent delegation and SDD workflow.

```bash
rm -rf ~/.pi/agent/extensions/plan-mode
```

### Remove custom todo.ts

Replaced by `@juicesharp/rpiv-todo` (provides `todo` tool, `/todos` command, live overlay).

```bash
rm -f ~/.pi/agent/extensions/todo.ts
```

### Remove old pi-memory directory

Replaced by pi-blackhole observational memory.

```bash
rm -rf ~/.pi/agent/memory
```

### Remove Engram binary (if previously installed)

Engram was used by gentle-engram for persistent memory. No longer needed.

```bash
# If installed via go
rm -f ~/go/bin/engram

# If installed via homebrew
brew uninstall gentleman-programming/tap/engram 2>/dev/null || true
```

Also remove any Engram MCP server entry from `~/.pi/agent/mcp.json` if present.

### Remove modelOverrides block from settings.json (dead config)

Older versions of this doc required a `providers.aivo.modelOverrides` block in `~/.pi/agent/settings.json` as a "workaround for a Pi bug". That diagnosis was wrong: pi reads `contextWindow` directly from `~/.pi/agent/models.json` (default 128000 if omitted), and pi does **not** read `providers` from settings.json at all — the block was never applied. Remove it if present (no-op on fresh installs):

```bash
cd ~/.pi/agent && jq 'del(.providers.aivo.modelOverrides)
    | if ((.providers // {}) | to_entries | all(.value == {} or .value == null)) then del(.providers) else . end' \
  settings.json > settings.json.tmp && mv settings.json.tmp settings.json
```

## Install Packages

Run in order (pi-ai must come before pi-web-access and pi-blackhole):

```bash
# Core dependencies
pi install npm:@earendil-works/pi-ai
pi install npm:pi-web-access

# Context management
pi install git:github.com/tavasti/pi-capitals-context.git

# Loop detection and compaction
pi install git:github.com/tavasti/pi-loop-police.git
pi install npm:pi-blackhole
pi install git:github.com/tavasti/pi-compact-meter
pi install git:github.com/tavasti/pi-compact-recovery.git

# Subagents and collaboration
pi install npm:pi-subagents-j0k3r
pi install npm:pi-intercom

# SDD workflow
pi install npm:@felipefontoura/pi-sdd-kit

# Tools and utilities
pi install npm:pi-lens
pi install npm:@juicesharp/rpiv-todo
pi install npm:@juicesharp/rpiv-ask-user-question
pi install npm:pi-btw
```

**No MCP package needed** — pi ≥ 1.11 ships MCP support as a built-in extension (`builtin:mcp`, enabled by default, listed under Built-in in `pi config`). Do NOT install `pi-mcp-extension`: an extension registering `/mcp` replaces the built-in and causes a startup warning.

## Install MemoryWiki (Cross-Session Memory)

MemoryWiki provides project-scoped and global memory via MCP, complementing pi-blackhole's in-session observational memory. Blackhole captures decisions during a session; MemoryWiki persists them across sessions.

Requires `pipx` (install with your package manager if missing).

```bash
# Install MemoryWiki — the [mcp] extra is REQUIRED, omitting it breaks the MCP server
# This is the ONLY correct syntax — do not split the quotes or move [mcp]
pipx install "memorywiki[mcp] @ git+https://github.com/MemoryWiki/MemoryWiki.git@main"

# Verify the MCP server binary was installed
pipx list | grep memorywiki
which memorywiki-mcp

# Create memory root directories
mkdir -p ~/.agent_memory/project
mkdir -p ~/.agent_memory/global
```

**CRITICAL: The `[mcp]` extra must be included.** Without it, the `memorywiki-mcp` binary is not installed and pi's built-in MCP cannot spawn the server. Tools like `mcp__memorywiki_memory__memorywiki_recall` will not appear.

**If MemoryWiki was installed without `[mcp]`:** Reinstall with the correct command:

```bash
pipx uninstall memorywiki
pipx install "memorywiki[mcp] @ git+https://github.com/MemoryWiki/MemoryWiki.git@main"
```

**Why pipx?** MemoryWiki is a Python package with CLI tools. pipx isolates it in its own virtual environment, avoiding conflicts with system Python. The MCP server binary is `memorywiki-mcp`.

**How it works:** pi's built-in MCP extension (`builtin:mcp`) reads `~/.pi/agent/mcp.json`, connects servers in the background at session start, and registers tools as `mcp__<server>__<tool>` — for MemoryWiki: `mcp__memorywiki_memory__*` (e.g. `mcp__memorywiki_memory__memorywiki_recall`, `mcp__memorywiki_memory__memorywiki_write_session`; the `-` in the server name is sanitized to `_`). Inspect connections with `/mcp` in a session or `pi mcp list` in a shell.

**Writes enabled by default:** Two env vars in mcp.json control writes:

- `MEMORY_MCP_WRITE_ENABLED=true` — allows writing project-scoped memories
- `MEMORY_GLOBAL_WRITE_ENABLED=true` — allows writing global memories (shared across projects)
Both are enabled. Remove them to restrict writes.

## Post-Install Customizations

### Pi native compaction (keep enabled)

Pi's built-in compaction must remain ENABLED (`compaction.enabled = true`). pi-blackhole does NOT replace Pi's compaction — it hooks into `session_before_compact` and replaces the output with its own structured summary + observational memory. If Pi's compaction is disabled, the hook never fires and blackhole never compacts.

**How it works:** Pi's compaction triggers at its own threshold → fires `session_before_compact` → blackhole's hook intercepts → produces structured vcc summary + OM injection → returns as the compaction result. Blackhole is the engine, Pi's compaction is the trigger.

### Compaction statistics (pi-compact-meter)

Pi's built-in `reserveTokens` in `settings.json` handles headroom-based compaction:
`shouldCompact = contextTokens > contextWindow - reserveTokens`

`pi-compact-meter` is a lightweight stats reporter — it records compaction events and shows a footer summary.

**Set `reserveTokens`** in `~/.pi/agent/settings.json` to control when compaction fires:

```json
"compaction": {
  "enabled": true,
  "reserveTokens": 7000,
  "keepRecentTokens": 20000
}
```

**Stats:** After compaction, the footer shows `compact: Nx, max ... / avg ... of ...`. Stats are per-session, stored in `/tmp/pi-compact-meter-<sessionId>.json`.

### Model contextWindow (no config needed)

Pi reads `contextWindow` directly from `~/.pi/agent/models.json` when building the runtime model object (default 128000 if omitted), and compaction thresholds (`reserveTokens`) use that value. Keep `contextWindow` correct in `models.json` when adding or changing models — nothing else to configure.

An older version of this doc required a `providers.aivo.modelOverrides` block in `settings.json` — that was a misdiagnosis; pi never read `providers` from settings.json. Remove the block per "Remove modelOverrides block from settings.json" above.

**How it works:** Pi's `reserveTokens` controls WHEN compaction starts; blackhole decides WHAT summary gets written (via `session_before_compact`). pi-compact-meter just reports stats.

### HTTP idle timeout (`httpIdleTimeoutMs`)

`httpIdleTimeoutMs` in `settings.json` (milliseconds) is the **maximum idle gap while waiting for HTTP headers or body chunks** — it resets on every received chunk, so it is NOT a total-request cap. Default: `300000` (5 min). When it fires, pi aborts the in-flight request with `Request timed out.` and any generation in progress is discarded. `0` disables it.

**When to raise it:** local/slow models with long thinking phases (e.g. Qwen3.8-27B with a 146k context — every token is slower and thinking pauses stretch out) can go silent on the wire for more than 5 minutes mid-generation. The default then kills otherwise-healthy runs. Set a value comfortably above the longest realistic pause:

```json
"httpIdleTimeoutMs": 600000
```

The benchmark worker config (`~/.pi/benchmark/worker-test/settings.json`) uses `600000` (10 min). For headless scripts, prefer a finite value over `0` so a truly dead connection still fails instead of hanging forever — the script's own stall detector is the final backstop.

**Requires pi restart** to take effect (settings are read at session start).

## Create Files

### `~/.pi/web-search.json` — Headless web search

```json
{
  "workflow": "none"
}
```

### `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`

Note: Pi's `reserveTokens` in `settings.json` controls compaction timing. Set blackhole's `compactAfterTokens` high (e.g. 999999) so Pi's native `reserveTokens` is the only trigger.

```json
{
  "compaction": "auto",
  "compactionEngine": "blackhole",
  "tailBehavior": "pi-default",
  "midRunCompaction": "resume",
  "compactAfterTokens": 999999,
  "memory": true,
  "observeAfterTokens": 15000,
  "reflectAfterTokens": 25000,
  "dropperPressureThreshold": 0.70,
  "agentMaxTurns": 16,
  "observationsPoolMaxTokens": 20000,
  "observationsPoolTargetTokens": 10000,
  "reflectorInputMaxTokens": 80000,
  "dropperInputMaxTokens": 80000,
  "observerChunkMaxTokens": 40000,
  "debug": false,
  "debugLog": false
}
```

### `~/.pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json`

```json
{
  "MIN_THINKING_WINDOW": 80,
  "MAX_THINKING_WINDOW": 2000,
  "CHECK_STRIDE": 50,
  "PARA_MIN_LEN": 40,
  "PARA_FINGERPRINT_LEN": 60,
  "PARA_LOOP_THRESHOLD": 30,
  "STAGNATION_WINDOW": 8,
  "STAGNATION_THRESHOLD": 0.85,
  "FILE_READ_LIMIT": 30,
  "SEARCH_EXPAND_LIMIT": 8,
  "CONSECUTIVE_LOOP_LIMIT": 8,
  "TOOL_CALL_REPEAT_MIN": 8,
  "TOOL_LOOP_BAN": 0
}
```

**permission-gate.ts** — Replaces the command-safety functionality gentle-pi previously provided. Blocks `rm -rf`, `sudo`, `chmod/chown 777`, `pip --break-system-packages`, and `git clean` in headless mode. Pi ships it as an example — copy it if missing:

```bash
cp $(find ~/.nvm/versions/node/*/lib/node_modules/@earendil-works/pi-coding-agent/examples/extensions/permission-gate.ts 2>/dev/null | head -1) \
   ~/.pi/agent/extensions/permission-gate.ts
```

**handoff.ts** — Custom extension for targeted context transfer to a new session. Instead of lossy compaction, it extracts relevant context and generates a focused prompt. Usage: `/handoff <description of next task>`. Copy `handoff.ts` from the pi-setup repository:

```bash
cp /path/to/pi-setup/handoff.ts ~/.pi/agent/extensions/handoff.ts
```

### `~/.pi/agent/mcp.json` — MemoryWiki MCP server

Replace `PI_PIPX_PYTHON` with the actual path from `pipx inspect memorywiki | grep python` or find it at `~/.local/share/pipx/venvs/memorywiki/bin/python`.

```json
{
  "mcpServers": {
    "memorywiki-memory": {
      "command": "PI_PIPX_PYTHON",
      "args": ["-m", "memorywiki_mcp", "--transport", "stdio"],
      "timeout": 30,
      "description": "Long-term cross-session memory (MemoryWiki): hybrid recall, session summaries, crystallized semantic/procedural knowledge.",
      "env": {
        "PYTHONPATH": "PI_PIPX_SITE_PACKAGES",
        "MEMORY_BACKEND": "local",
        "MEMORY_PROJECT_ROOT": "$HOME/.agent_memory/project",
        "MEMORY_GLOBAL_ROOT": "$HOME/.agent_memory/global",
        "MEMORY_TIMEZONE": "UTC",
        "MEMORY_MCP_WRITE_ENABLED": "true",
        "MEMORY_GLOBAL_WRITE_ENABLED": "true"
      }
    }
  }
}
```

**Format notes (builtin:mcp, pi ≥ 1.11):** stdio is inferred from `command` — do not include `transport`, `settings`, `lifecycle`, or `toolPrefix` (those were pi-mcp-extension fields; pi keeps unknown fields silently, so a stale file can behave oddly). `timeout` is in **seconds**. Servers connect automatically at session start (no lifecycle setting needed).

**Finding the paths:** Run `pipx inspect memorywiki` to find the Python binary and site-packages path. Replace `PI_PIPX_PYTHON` with the python binary and `PI_PIPX_SITE_PACKAGES` with the site-packages directory.

**Important:** Replace `$HOME` in `MEMORY_PROJECT_ROOT` and `MEMORY_GLOBAL_ROOT` with your actual absolute home directory path (e.g. `/home/username`). Prefer absolute paths for `command` and `env` values; the built-in MCP supports `${VAR}` expansion in env values, but absolute paths are unambiguous.

**To disable writes:** Remove `MEMORY_MCP_WRITE_ENABLED` (project writes) and/or `MEMORY_GLOBAL_WRITE_ENABLED` (global writes) from the `env` object.

**To disable MemoryWiki:** Remove the `mcp.json` file or comment out the `mcpServers` section.

## Verify

### Check packages in settings.json

```bash
cat ~/.pi/agent/settings.json | jq '.packages'
```

Expected packages (in order — **pi-ai must be first**):

```
npm:@earendil-works/pi-ai
npm:pi-web-access
npm:pi-blackhole (upstream k0valik/pi-blackhole)
git:github.com/tavasti/pi-loop-police.git
git:github.com/tavasti/pi-capitals-context.git
npm:pi-subagents-j0k3r
npm:pi-intercom
npm:pi-lens
npm:@juicesharp/rpiv-todo
npm:@juicesharp/rpiv-ask-user-question
npm:pi-btw
git:github.com/tavasti/pi-compact-meter
npm:@felipefontoura/pi-sdd-kit
git:github.com/tavasti/pi-compact-recovery.git
```

### Check all config files exist

```bash
# Run this — every line should say "OK"
for f in \
  ~/.pi/web-search.json \
  ~/.pi/agent/pi-blackhole/pi-blackhole-config.json \
  ~/.pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json \
  ~/.pi/agent/extensions/permission-gate.ts \
  ~/.pi/agent/git/github.com/tavasti/pi-compact-recovery/extensions/compact-recovery.json \
  ~/.pi/agent/mcp.json \
; do
  test -f "$f" && echo "OK: $f" || echo "MISSING: $f"
done
```

### Check MemoryWiki is installed

```bash
# pipx should list memorywiki
pipx list | grep memorywiki

# MCP server should respond (pi mcp list connects and validates mcp.json; exit 0 = healthy)
pi mcp list

# Or probe the server directly without pi
MEMORY_BACKEND=local MEMORY_PROJECT_ROOT=~/.agent_memory/project MEMORY_GLOBAL_ROOT=~/.agent_memory/global \
  timeout 5 memorywiki-mcp --transport stdio <<< '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}'

# Memory directories should exist
test -d ~/.agent_memory/project && echo "OK: project memory" || echo "MISSING: project memory"
test -d ~/.agent_memory/global && echo "OK: global memory" || echo "MISSING: global memory"
```

### Check contextWindow comes from models.json

```bash
# Dead override block must be gone
cat ~/.pi/agent/settings.json | jq '.providers.aivo.modelOverrides'
# Expected: null

# Runtime context windows must match the values in models.json
pi --list-models aivo
```

### Restart pi and verify commands

- `/sdd-init` — bootstrap openspec/config.yaml (from pi-sdd-kit)
(session logging handled by Pi's built-in .jsonl session logs)
- `todo` tool and `/todos` command available (from rpiv-todo)
- `/caps` command available (from pi-capitals-context)
- `/btw` side conversation works (from pi-btw)
- Subagent delegation works (from pi-subagents-j0k3r)

## Troubleshooting

**Cannot find module .../pi-ai/dist/index.js/compat** — pi too old. Run `pi update` and restart.

**Cannot find module @earendil-works/pi-ai** — install pi-ai first, then the affected packages. If pi won't start, temporarily remove `npm:pi-web-access` and `npm:pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

**Web search not working** — check `~/.pi/web-search.json` has `workflow: "none"`.

**SDD skills not loading** — check `.atl/skill-registry.md` exists in your project, or manually load skills via the agent.

**Compaction not working** — verify pi-blackhole config exists, Pi's native compaction is enabled, and `reserveTokens` is set in settings.json.

**`Request timed out.` mid-generation on a local model** — the `httpIdleTimeoutMs` idle gap (default 5 min) fired while the model was still thinking/generating. Raise it (see `httpIdleTimeoutMs` above) and restart pi. Note the gap is between wire chunks, not total generation time — a 20-minute continuous stream never trips it.

## Reference

### SDD Commands (pi-sdd-kit)

| Command | Purpose |
| --- | --- |
| `/sdd-init` | Create or refresh openspec/config.yaml |
| `/sdd-new` | Start new SDD workflow |
| `/sdd-ff` | Fast-forward SDD |
| `/sdd-continue` | Continue existing SDD |

### Kept Commands (from previous setup)

| Command | Purpose |
| --- | --- |
| `/todos` | View todos (rpiv-todo) |
| `/caps` | Toggle CAPS context files |
(session logging handled by Pi's built-in .jsonl session logs)
| `/handoff <text>` | Transfer context to new session (manual, via agent) |
| `/loop-police` | Check loop detection |
| `/loop-police set KEY=VAL` | Tune loop detection live |
| `/btw` | Side conversation channel (pi-btw) |

### Work Routing

Work is routed through the smallest safe workflow:

| Request shape | Workflow |
| --- | --- |
| Small, clear, local edit | Inline direct work |
| Unknown codebase area or context-heavy investigation | Focused subagent delegation |
| Large, ambiguous, architectural, or high-review-risk change | SDD/OpenSpec flow via pi-sdd-kit |

### Memory

**pi-blackhole** — Observational memory via background agents (observer/reflector/dropper). Memory is automatically captured during sessions — decisions, discoveries, and bug fixes are preserved across sessions through compaction summaries and the observations pool. This is in-session memory that survives compaction.

**MemoryWiki** — Cross-session project-scoped memory via MCP. Tools appear as `mcp__memorywiki_memory__*`. Stores structured knowledge in `~/.agent_memory/project/` (per-project) and `~/.agent_memory/global/` (shared across projects). Complements blackhole: blackhole handles the current session's observations, MemoryWiki persists knowledge across sessions and machines.

| Aspect | pi-blackhole | MemoryWiki |
| --- | --- | --- |
| Scope | In-session, survives compaction | Cross-session, persistent |
| Trigger | Automatic (observer/reflector) | On-demand (tool calls) |
| Storage | Observations pool + compaction summary | SQLite + file index |
| Transport | Pi extension hook | MCP via stdio |

### Loop-Police Config

```json
{
  "MIN_THINKING_WINDOW": 80,
  "MAX_THINKING_WINDOW": 2000,
  "CHECK_STRIDE": 50,
  "PARA_MIN_LEN": 40,
  "PARA_FINGERPRINT_LEN": 60,
  "PARA_LOOP_THRESHOLD": 30,
  "STAGNATION_WINDOW": 8,
  "STAGNATION_THRESHOLD": 0.85,
  "FILE_READ_LIMIT": 30,
  "SEARCH_EXPAND_LIMIT": 8,
  "CONSECUTIVE_LOOP_LIMIT": 8,
  "TOOL_CALL_REPEAT_MIN": 8,
  "TOOL_LOOP_BAN": 0
}
```

Key changes from defaults: FILE_READ_LIMIT 4→30, SEARCH_EXPAND_LIMIT 3→8, STAGNATION_WINDOW 4→8, PARA_LOOP_THRESHOLD 3→30, CONSECUTIVE_LOOP_LIMIT 2→8, TOOL_CALL_REPEAT_MIN (custom) = 8.

### pi-blackhole Config

Note: Pi's `reserveTokens` in `settings.json` controls compaction timing. Set blackhole's `compactAfterTokens` high (e.g. 999999) so Pi's native `reserveTokens` is the only trigger.

```json
{
  "compaction": "auto",
  "compactionEngine": "blackhole",
  "tailBehavior": "pi-default",
  "midRunCompaction": "resume",
  "compactAfterTokens": 999999,
  "memory": true,
  "observeAfterTokens": 15000,
  "reflectAfterTokens": 25000,
  "dropperPressureThreshold": 0.70,
  "agentMaxTurns": 16,
  "observationsPoolMaxTokens": 20000,
  "observationsPoolTargetTokens": 10000,
  "reflectorInputMaxTokens": 80000,
  "dropperInputMaxTokens": 80000,
  "observerChunkMaxTokens": 40000,
  "debug": false,
  "debugLog": false
}
```
