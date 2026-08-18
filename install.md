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

# Old model-aware compaction replaced by pi-compact-trigger
pi uninstall npm:pi-model-aware-compaction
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
pi install npm:pi-blackhole
pi install git:github.com/tavasti/pi-compact-trigger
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

### Headroom-based compaction (pi-compact-trigger)

Blackhole's `compactAfterTokens` is a single static number — it can't adapt when you switch between models with different context windows. `pi-compact-trigger` solves this: fixed headroom buffer (default 20k tokens) that scales automatically across all models.

**Concept:** `compact when: usedTokens > contextWindow - headroomTokens`

| Model | Context | Headroom | Fires At |
| --- | --- | --- | --- |
| Qwen3.6-27B-Q8 | 84,500 | 20,000 | 64,500 |
| Qwen3.5-122B | 120,000 | 20,000 | 100,000 |
| North-Mini-Code | 319,000 | 20,000 | 299,000 |

**Edit `~/.pi/agent/git/github.com/tavasti/pi-compact-trigger/extensions/compact-trigger/config.json`** — adjust headroom:

```json
{
  "headroomTokens": 20000,
  "models": {
    "Qwen3.6-27B-Q8*": 25000
  }
}
```

- `headroomTokens`: default buffer for all models
- `models`: per-model overrides (glob patterns with `*` supported)

**Set `reserveTokens`** in `~/.pi/agent/settings.json` to provide enough buffer for tool results + system overhead between compaction checks:

```json
"compaction": {
  "enabled": true,
  "reserveTokens": 25000,
  "keepRecentTokens": 20000
}
```

**Stats:** After compaction, the footer shows `compact: Nx, max ... / avg ... of ...`. Stats are per-session, stored in `/tmp/pi-compact-trigger-<sessionId>.json`.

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

**How it works:** pi-compact-trigger decides WHEN compaction starts (headroom-based); blackhole decides WHAT summary gets written (via `session_before_compact`). They are compatible and complementary.

## Create Files

### `~/.pi/web-search.json` — Headless web search

```json
{
  "workflow": "none"
}
```

### `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`

Note: `compactAfterTokens` is overridden by `pi-compact-trigger` when installed (headroom-based thresholds). Set blackhole's `compactAfterTokens` high (e.g. 999999) if you want only pi-compact-trigger to control compaction timing.

```json
{
  "compaction": "auto",
  "compactionEngine": "blackhole",
  "tailBehavior": "minimal",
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
npm:pi-blackhole (upstream k0valik/pi-blackhole v0.4.5)
git:github.com/tavasti/pi-loop-police.git
git:github.com/tavasti/pi-capitals-context.git
git:github.com/tavasti/pi-session-logger
npm:pi-subagents-j0k3r
npm:pi-intercom
npm:pi-lens
npm:@juicesharp/rpiv-todo
npm:@juicesharp/rpiv-ask-user-question
npm:pi-btw
git:github.com/tavasti/pi-compact-trigger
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

**Cannot find module @earendil-works/pi-ai** — install pi-ai first, then the affected packages. If pi won't start, temporarily remove `npm:pi-web-access` and `npm:pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

**Web search not working** — check `~/.pi/web-search.json` has `workflow: "none"`.

**SDD skills not loading** — check `.atl/skill-registry.md` exists in your project, or manually load skills via the agent.

**Compaction not working** — verify pi-blackhole config exists, Pi's native compaction is enabled, and pi-compact-trigger config.json is in place.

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

Note: `compactAfterTokens` is overridden by `pi-compact-trigger` when installed (headroom-based thresholds). Set blackhole's `compactAfterTokens` high (e.g. 999999) if you want only pi-compact-trigger to control compaction timing.

```json
{
  "compaction": "auto",
  "compactionEngine": "blackhole",
  "tailBehavior": "minimal",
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
