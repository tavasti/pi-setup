# Pi Setup Checklist

Headless Pi setup — subagent orchestration, SDD workflow via [pi-sdd-kit](https://github.com/felipefontoura/pi-sdd-kit), compaction via pi-blackhole, and review guardrails.

Pi is already installed. Run these steps inside a running Pi session.

## Prerequisites

Run `pi update` first — extensions need a recent pi version (compat exports).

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
pi install git:github.com/k0valik/pi-blackhole.git
pi install npm:pi-model-aware-compaction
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

# Session logging
pi install git:github.com/tavasti/pi-session-logger
```

## Post-Install Customizations

### Pi native compaction (keep enabled)

Pi's built-in compaction must remain ENABLED (`compaction.enabled = true`). pi-blackhole does NOT replace Pi's compaction — it hooks into `session_before_compact` and replaces the output with its own structured summary + observational memory. If Pi's compaction is disabled, the hook never fires and blackhole never compacts.

**How it works:** Pi's compaction triggers at its own threshold → fires `session_before_compact` → blackhole's hook intercepts → produces structured vcc summary + OM injection → returns as the compaction result. Blackhole is the engine, Pi's compaction is the trigger.

### Model-aware compaction thresholds

Blackhole's `compactAfterTokens` is a single static number — it can't adapt when you switch between models with different context windows. `pi-model-aware-compaction` solves this: percentage-based thresholds per model, with wildcard patterns.

**Install:** Already installed above. Create config:

```bash
cp ~/.pi/agent/npm/node_modules/pi-model-aware-compaction/extensions/model-aware-compaction/config.json.example \
   ~/.pi/agent/npm/node_modules/pi-model-aware-compaction/extensions/model-aware-compaction/config.json
```

**Edit `config.json`** — adjust thresholds per model (percentage of context used before compaction triggers):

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

### Model contextWindow override (workaround for Pi bug)

Pi does not read `contextWindow` from `~/.pi/agent/models.json` when building the runtime model object — it defaults to 0, which breaks all proactive compaction (thresholds become nonsensical). The only way to inject `contextWindow` is via `modelOverrides` in `settings.json`.

**Apply this to `settings.json`** — merge the `providers` section, listing each model with its matching `contextWindow` from `models.json`:

```json
{
  "providers": {
    "aivo": {
      "modelOverrides": {
        "Qwen3.6-27B-default": { "contextWindow": 160300 },
        "Qwen3.6-27B-coder": { "contextWindow": 160300 },
        "Qwen3.6-27B-Q8-default": { "contextWindow": 84500 },
        "Qwen3.6-27B-Q8-coder": { "contextWindow": 84500 },
        "Qwen3.6-35B-default": { "contextWindow": 200000 },
        "Qwen3.6-35B-creative": { "contextWindow": 200000 },
        "Qwen3.6-35B-coder": { "contextWindow": 262144 },
        "Qwen3.6-35B-longctx": { "contextWindow": 262144 },
        "gemma-4-31B-default": { "contextWindow": 118000 },
        "gemma-4-31B-coder": { "contextWindow": 118000 },
        "gemma-4-12b-default": { "contextWindow": 262144 },
        "gemma-4-12b-coder": { "contextWindow": 262144 },
        "Qwen3.5-122B-default": { "contextWindow": 120000 },
        "Qwen3.5-122B-coder": { "contextWindow": 120000 },
        "Qwen3.5-122B-longctx": { "contextWindow": 262144 },
        "Ornith-1.0-35B-default": { "contextWindow": 262144 },
        "Ornith-1.0-35B-coder": { "contextWindow": 262144 },
        "North-Mini-Code-1.0-default": { "contextWindow": 319000 },
        "North-Mini-Code-1.0-coder": { "contextWindow": 319000 }
      }
    }
  }
}
```

If you add or remove models from `models.json`, update this section accordingly. Values must match the `contextWindow` in `~/.pi/agent/models.json`.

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

See `state.md` section "Decisions Made (2026-07-25)" for full details and backup locations.

**How it works:** model-aware-compaction decides WHEN compaction starts (percentage-based); blackhole decides WHAT summary gets written (via `session_before_compact`). They are compatible and complementary.

## Create Files

### `~/.pi/web-search.json` — Headless web search

```json
{
  "workflow": "none"
}
```

### `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`

Note: `compactAfterTokens` is overridden by `pi-model-aware-compaction` when installed (percentage-based thresholds per model). Blackhole config still needs the key but model-aware-compaction controls the actual trigger.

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

**permission-gate.ts** — Replaces the command-safety functionality gentle-pi previously provided. Blocks `rm -rf`, `sudo`, and `chmod/chown 777` in headless mode. Pi ships it as an example — copy it if missing:

```bash
cp $(find ~/.nvm/versions/node/*/lib/node_modules/@earendil-works/pi-coding-agent/examples/extensions/permission-gate.ts 2>/dev/null | head -1) \
   ~/.pi/agent/extensions/permission-gate.ts
```

## Verify

### Check packages in settings.json

```bash
cat ~/.pi/agent/settings.json | jq '.packages'
```

Expected packages (in order — **pi-ai must be first**):

```
npm:@earendil-works/pi-ai
npm:pi-web-access
git:github.com/k0valik/pi-blackhole.git
git:github.com/tavasti/pi-loop-police.git
git:github.com/tavasti/pi-capitals-context.git
git:github.com/tavasti/pi-session-logger
npm:pi-subagents-j0k3r
npm:pi-intercom
npm:pi-lens
npm:@juicesharp/rpiv-todo
npm:@juicesharp/rpiv-ask-user-question
npm:pi-btw
npm:pi-model-aware-compaction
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
; do
  test -f "$f" && echo "OK: $f" || echo "MISSING: $f"
done
```

### Check modelOverrides are set

```bash
cat ~/.pi/agent/settings.json | jq '.providers.aivo.modelOverrides | length'
```

Expected: `19` (one entry per model in `models.json`). If `null` or `0`, the contextWindow override is missing and compaction will not trigger proactively.

### Restart pi and verify commands

- `/sdd-init` — bootstrap openspec/config.yaml (from pi-sdd-kit)
- `/session-log` command works
- `todo` tool and `/todos` command available (from rpiv-todo)
- `/caps` command available (from pi-capitals-context)
- `/btw` side conversation works (from pi-btw)
- Subagent delegation works (from pi-subagents-j0k3r)

## Troubleshooting

**Cannot find module .../pi-ai/dist/index.js/compat** — pi too old. Run `pi update` and restart.

**Cannot find module @earendil-works/pi-ai** — install pi-ai first, then the affected packages. If pi won't start, temporarily remove `npm:pi-web-access` and `git:github.com/k0valik/pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

**Web search not working** — check `~/.pi/web-search.json` has `workflow: "none"`.

**SDD skills not loading** — check `.atl/skill-registry.md` exists in your project, or manually load skills via the agent.

**Compaction not working** — verify pi-blackhole config exists and Pi's native compaction is enabled.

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
| `/session-log` | Open latest session log |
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

pi-blackhole provides observational memory via background agents (observer/reflector/dropper). Memory is automatically captured during sessions — decisions, discoveries, and bug fixes are preserved across sessions through compaction summaries and the observations pool.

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

Note: `compactAfterTokens` is overridden by `pi-model-aware-compaction` when installed (percentage-based thresholds per model). Blackhole config still needs the key but model-aware-compaction controls the actual trigger.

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
