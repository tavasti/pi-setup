# Pi Installation Checklist

Headless setup. Pi is already installed. Run these steps inside a running Pi session.

## Prerequisites

Run `pi update` first — extensions need a recent pi version (compat exports).

## Uninstall Old Packages

```bash
pi uninstall npm:@latent-variable/pi-auto-continue
pi uninstall git:github.com/sebaxzero/pi-loop-police.git
pi uninstall npm:pi-capitals-context
```

Also remove them from `~/.pi/agent/settings.json` if still listed.

### Remove db0 (replaced by pi-memory)

db0 was replaced by pi-memory. If you previously installed db0, remove it:

```bash
rm -rf ~/.pi/agent/extensions/db0
rm -f ~/.pi/agent/extensions/db0.sqlite ~/.pi/agent/db0.sqlite
```

Also remove any `db0` entry from `~/.pi/agent/settings.json` packages array if present.

### Remove summarize.ts (dead code)

`summarize.ts` was hardcoded to `openai/gpt-5.2` — requires an external API and pays per call. Functionally identical to just typing "summarize" to the agent, only with a prettier viewer. Removed.

```bash
rm -f ~/.pi/agent/extensions/summarize.ts
```

## Install Packages

Run in order (pi-ai must come before pi-web-access and pi-blackhole):

```bash
pi install npm:@earendil-works/pi-ai
pi install npm:pi-web-access
pi install npm:pi-continue
pi install npm:pi-goal-pro
pi install git:github.com/tavasti/pi-loop-police.git
pi install git:github.com/k0valik/pi-blackhole.git
pi install npm:pi-model-aware-compaction
pi install git:github.com/tavasti/pi-capitals-context.git
```

## Install pi-memory + qmd

Plain markdown memory with semantic search via qmd.

```bash
pi install npm:pi-memory
npm install -g @tobilu/qmd
```

qmd provides keyword (BM25), semantic (vector), and deep (hybrid) search across memory files. Without it, only core tools work — no `memory_search`.

**Exit summary:** Use `/quit` or `ctrl-d` to exit Pi — this triggers the session summary (decisions, lessons, follow-ups written to daily log). `ctrl-c` does NOT trigger the summary.

## Create Files

### `~/.pi/web-search.json` — Headless web search

```json
{
  "workflow": "none"
}
```

### `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`

Note: `compactAfterTokens` is overridden by `pi-model-aware-compaction` when installed (percentage-based thresholds per model).

```json
{
  "compaction": "auto",
  "compactionEngine": "blackhole",
  "tailBehavior": "minimal",
  "compactAfterTokens": 81000,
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

### `~/.pi/agent/extensions/pi-continue.json`

```json
{
  "enabled": true,
  "midRunGuardEnabled": true,
  "continuationArtifactMode": "always",
  "showAfterCompact": true
}
```

### Install Remaining Extensions

```bash
# Session activity logger — writes structured markdown to <project>/.pi/session-log/
pi install git:github.com/tavasti/pi-session-logger
```

- `plan-mode/index.ts` + `plan-mode/utils.ts` — Read-only exploration mode (from this repo)
- `todo.ts` — Todo management

**permission-gate.ts** — not needed as separate install. Pi ships it as an example at `packages/coding-agent/examples/extensions/permission-gate.ts`. Copy manually if desired.

## Verify

### Check packages in settings.json

```bash
cat ~/.pi/agent/settings.json | jq '.packages'
```

Expected packages (in order — **pi-ai must be first**):

```
npm:@earendil-works/pi-ai
npm:pi-web-access
npm:pi-continue
npm:pi-goal-pro
git:github.com/tavasti/pi-loop-police.git
git:github.com/k0valik/pi-blackhole.git
git:github.com/tavasti/pi-capitals-context.git
npm:pi-memory
git:github.com/tavasti/pi-session-logger
```

### Check all config files exist

```bash
# Run this — every line should say "OK"
for f in \
  ~/.pi/web-search.json \
  ~/.pi/agent/pi-blackhole/pi-blackhole-config.json \
  ~/.pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json \
  ~/.pi/agent/extensions/pi-continue.json \
  ~/.pi/agent/extensions/todo.ts \
  ~/.pi/agent/extensions/plan-mode/index.ts \
  ~/.pi/agent/memory/MEMORY.md\
; do
  test -f "$f" && echo "OK: $f" || echo "MISSING: $f"
done
```

### Check pi-memory + qmd

```bash
# qmd CLI
test -x $(which qmd) && echo "OK: qmd installed" || echo "MISSING: qmd"

# Memory directory (created on first Pi use)
test -d ~/.pi/agent/memory && echo "OK: memory directory exists" || echo "NOT YET CREATED (run Pi first)"
```

### Restart pi and verify commands

- `/session-log` command works
- `memory_write`, `memory_read`, `scratchpad`, `memory_status` tools available
- `/goal`, `/caps`, `/plan` commands available

## Pi Native Compaction (keep enabled)

    Pi's built-in compaction must remain ENABLED (`compaction.enabled = true`). pi-blackhole does NOT replace Pi's compaction — it hooks into `session_before_compact` and replaces the output with its own structured summary + observational memory. If Pi's compaction is disabled, the hook never fires and blackhole never compacts.
    
    ## Model-Aware Compaction
    
    `pi-model-aware-compaction` provides percentage-based compaction thresholds per model, solving the static `compactAfterTokens` problem.
    
    **Create config:**
    
    ```bash
    cp ~/.pi/agent/npm/node_modules/pi-model-aware-compaction/extensions/model-aware-compaction/config.json.example \
       ~/.pi/agent/npm/node_modules/pi-model-aware-compaction/extensions/model-aware-compaction/config.json
    ```
    
    **Edit `config.json`** — set thresholds as percentage of context used before compaction triggers:
    
    ```json
    {
      "global": 70,
      "models": {
        "Qwen3.6-27B-Q8*": 65,
        "Qwen3.6-27B-default": 70,
        "Qwen3.6-27B-coder": 70,
        "Qwen3.5-122B-default": 70,
        "Qwen3.5-122B-coder": 70,
        "gemma-4-31B*": 70,
        "Qwen3.6-35B-default": 75,
        "Qwen3.6-35B-creative": 75,
        "Qwen3.6-35B-coder": 80,
        "Qwen3.6-35B-longctx": 80,
        "Qwen3.5-122B-longctx": 80,
        "gemma-4-12b*": 80,
        "Ornith-1.0-35B*": 80,
        "unsloth/*": 80,
        "Qwen/Qwen3-4B*": 80
      }
    }
    ```
    
    **Set `reserveTokens`** in `~/.pi/agent/settings.json` to provide enough buffer for tool results + system overhead between compaction checks. Value of 25000 prevents `stopReason: "length"` (model runs out of output space) which happens when context fills too close to the window before compaction fires:
        
    ```json
    "compaction": {
      "enabled": true,
      "reserveTokens": 25000,
      "keepRecentTokens": 20000
    }
    ```
        
**Why 25000:** Pi checks compaction AFTER model responses. Tool results added after the check can push context well past the threshold. With contextWindow 84500 and reserveTokens 25000, compaction fires at 59500 — safe margin.

### Local Patch: `isContextOverflow` bug fix (GitHub #7020)

    Pi's `isContextOverflow` doesn't detect overflow when `stopReason: "length"` has `output > 0`. [Issue #7020](https://github.com/earendil-works/pi/issues/7020) is open. Apply this patch and re-apply after each `pi update`:

    ```bash
    # Back up originals
    BACKUP_DIR=~/.pi/agent/pi-patches-backups/$(date +%Y%m%d)
    mkdir -p "$BACKUP_DIR"

    # overflow.js exists in 3 locations — patch all of them
    for f in \
      $(find /home/$USER/.nvm/versions/node/*/lib/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/utils/overflow.js 2>/dev/null) \
      $(find ~/.pi/agent/npm/node_modules/@earendil-works/.pi-coding-agent-*/node_modules/@earendil-works/pi-ai/dist/utils/overflow.js 2>/dev/null) \
      ~/.pi/agent/npm/node_modules/@earendil-works/pi-ai/dist/utils/overflow.js; do
      [ -f "$f" ] || continue
      cp "$f" "$BACKUP_DIR/$(basename $(dirname $(dirname $(dirname $f))))-overflow.js.bak"
      sed -i 's/message.stopReason === "length" && message.usage.output === 0/message.stopReason === "length"/g' "$f"
      sed -i 's/contextWindow \* 0.99/contextWindow * 0.90/g' "$f"
    done

    # agent-session.js — only in the global pi-coding-agent
    AGENT_JS=$(find /home/$USER/.nvm/versions/node/*/lib/node_modules/@earendil-works/pi-coding-agent/dist/core/agent-session.js 2>/dev/null)
    if [ -f "$AGENT_JS" ]; then
      cp "$AGENT_JS" "$BACKUP_DIR/agent-session.js.bak"
      sed -i 's/return await this\._runAutoCompaction("threshold", false);/const willRetry = assistantMessage.stopReason === "length";\n            return await this._runAutoCompaction("threshold", willRetry);/' "$AGENT_JS"
    fi
    ```

    ## Troubleshooting

**Cannot find module .../pi-ai/dist/index.js/compat** — pi too old. Run `pi update` and restart.

**Cannot find module @earendil-works/pi-ai** — install pi-ai first, then the affected packages. If pi won't start, temporarily remove `npm:pi-web-access` and `git:github.com/k0valik/pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

**Web search not working** — check `~/.pi/web-search.json` has `workflow: "none"`.

## Reference

### Key Commands

| Command | Purpose |
| --- | --- |
| `/goal <text>` | Set goal, start autonomous work |
| `/goal status` | Check progress |
| `/goal pause` | Pause (or type any message — auto-suspends) |
| `/goal resume` | Resume |
| `/continue status` | Check continuation |
| `/loop-police` | Check loop detection |
| `/loop-police set KEY=VAL` | Tune live |
| `/plan` | Toggle read-only mode |
| `/todos` | View todos |
| `/session-log` | Open latest session log |
| `/caps` | Toggle CAPS context files |
| `/handoff <text>` | Transfer context to new session (manual, via agent) |

### pi-memory

Cross-session memory, plain markdown in `~/.pi/agent/memory/`. 5 tools: `memory_write`, `memory_read`, `scratchpad`, `memory_search` (qmd required), `memory_status`. Exit summary on `/quit` or `ctrl-d` (not `ctrl-c`). Optional semantic search via `qmd` CLI.

### session-logger

Writes `<project>/.pi/session-log/YYYY-MM-DDTHH-mm-ss.md` with prompts, thinking, tool calls. `/session-log` opens latest.
