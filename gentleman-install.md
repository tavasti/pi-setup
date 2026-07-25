# Gentle-Pi Installation Checklist

Headless setup with [gentle-pi](https://github.com/Gentleman-Programming/gentle-pi) — el Gentleman persona, SDD/OpenSpec workflow, subagent orchestration, strict TDD, and review guardrails.

Pi is already installed. Run these steps inside a running Pi session.

## Prerequisites

Run `pi update` first — extensions need a recent pi version (compat exports).

### Install Engram Binary

gentle-engram requires the [Engram](https://github.com/Gentleman-Programming/engram) binary (Go, no runtime deps beyond SQLite). Install one of:

**Homebrew (macOS / Linux):**

```bash
brew install gentleman-programming/tap/engram
```

**Go install (Linux / macOS):**

```bash
go install github.com/Gentleman-Programming/engram/cmd/engram@latest
# Binary goes to ~/go/bin/engram — ensure ~/go/bin is on PATH
```

**Prebuilt binary:** Download from [GitHub Releases](https://github.com/Gentleman-Programming/engram/releases), extract to a PATH directory.

## Uninstall Old Packages

Remove packages not in the gentle-pi stack or replaced by gentle-pi components:

```bash
# Packages removed — replaced by gentle-pi ecosystem
pi uninstall npm:@latent-variable/pi-auto-continue
pi uninstall npm:pi-continue
pi uninstall npm:pi-goal-pro
pi uninstall npm:pi-memory

# Old loop-police replaced by fork
pi uninstall git:github.com/sebaxzero/pi-loop-police.git
```

Also remove them from `~/.pi/agent/settings.json` if still listed:

- `npm:@latent-variable/pi-auto-continue`
- `npm:pi-continue`
- `npm:pi-goal-pro`
- `npm:pi-memory`
- `git:github.com/sebaxzero/pi-loop-police.git`

### Remove db0 (replaced by pi-memory, now replaced by gentle-engram)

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

Replaced by gentle-pi's work routing (inline / delegation / SDD).

```bash
rm -rf ~/.pi/agent/extensions/plan-mode
```

### Remove custom todo.ts

Replaced by `@juicesharp/rpiv-todo` (provides `todo` tool, `/todos` command, live overlay).

```bash
rm -f ~/.pi/agent/extensions/todo.ts
```

### Remove old pi-memory directory

Replaced by gentle-engram.

```bash
rm -rf ~/.pi/agent/memory
```

## Install Packages

Run in order (pi-ai must come before pi-web-access and pi-blackhole):

```bash
# Core dependencies
pi install npm:@earendil-works/pi-ai
pi install npm:pi-web-access

# Context management (kept from previous setup)
pi install git:github.com/tavasti/pi-capitals-context.git

# Loop detection and compaction (kept from previous setup)
pi install git:github.com/tavasti/pi-loop-police.git
pi install git:github.com/k0valik/pi-blackhole.git
pi install npm:pi-model-aware-compaction

# Gentle-pi ecosystem
pi install npm:gentle-pi
pi install npm:pi-subagents-j0k3r
pi install npm:pi-intercom
pi install npm:pi-mcp-adapter
pi install npm:gentle-engram
pi install npm:pi-lens
pi install npm:@juicesharp/rpiv-todo
pi install npm:@juicesharp/rpiv-ask-user-question
pi install npm:pi-btw
```

## Initialize gentle-engram

gentle-engram requires the Engram MCP adapter to be initialized:

```bash
pi-engram init
```

This configures the MCP connection between Pi and Engram for persistent memory.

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

    ### Local Patch: `isContextOverflow` bug fix (Pi 0.80.6–0.82.0, GitHub #7020)

    Pi's `isContextOverflow` doesn't detect overflow when `stopReason: "length"` has `output > 0`. A local patch fixes this. After `pi update`, re-apply:

    ```bash
    # Find the actual paths (may vary by pi version)
    OVERFLOW_JS=$(find ~/.pi/agent/npm/node_modules/@earendil-works/pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/utils/overflow.js 2>/dev/null)
    AGENT_JS=$(find ~/.pi/agent/npm/node_modules/@earendil-works/pi-coding-agent/dist/core/agent-session.js 2>/dev/null)

    # Patch 1: overflow.js — remove output===0 check, lower threshold
    # In isContextOverflow Case 3, replace:
    #   if (contextWindow && message.stopReason === "length" && message.usage.output === 0) {
    #       if (inputTokens >= contextWindow * 0.99) {
    # With:
    #   if (contextWindow && message.stopReason === "length") {
    #       if (inputTokens >= contextWindow * 0.90) {

    # Patch 2: agent-session.js — threshold path willRetry
    # In _checkCompaction, replace:
    #   return await this._runAutoCompaction("threshold", false);
    # With:
    #   const willRetry = assistantMessage.stopReason === "length";
    #   return await this._runAutoCompaction("threshold", willRetry);
    ```

    See `state.md` section "Decisions Made (2026-07-25)" for full details and backup locations.
    
    **How it works:** model-aware-compaction decides WHEN compaction starts (percentage-based); blackhole decides WHAT summary gets written (via `session_before_compact`). They are compatible and complementary.
    
    ### Remove Spanish language responses

gentle-pi defaults to Rioplatense Spanish (voseo) when you write in Spanish. To disable this entirely, edit **four** files in `~/.pi/agent/npm/node_modules/gentle-pi/`:

**1. `extensions/gentle-ai.ts`** — Remove Spanish from persona prompts:

In `GENTLEMAN_PERSONA_PROMPT`, replace the Spanish line with:

```
- Always respond in the same language the user writes in.
```

In `NEUTRAL_PERSONA_PROMPT`, replace the Spanish line with:

```
- Always respond in the same language the user writes in.
```

Replace the `languageBoundary` ternial with:

```
"Language: always respond in the same language the user writes in."
```

**2. `assets/orchestrator.md`** — Remove "Spanish variant" reference:

Replace:

```
Reply-language style and the active persona's Spanish variant are defined once...
```

With:

```
Reply-language style is defined once in the identity/harness section above...
```

In the "Public/contextual comments" paragraph, replace the Spanish examples:

```
Spanish issue/thread -> Spanish comment. English thread -> English comment.
```

With:

```
Match the language of the thread or issue.
```

And remove `Spanish comments default to neutral/professional Spanish...`.

**3. `assets/orchestrator-delegation.md`** — Remove Spanish examples:

Replace:

```
even when the user speaks Spanish.
```

With:

```
(remove this phrase entirely)
```

Replace:

```
Ask a subagent to produce Spanish only when its output is intended to be pasted directly to the user, a PR/comment/reply in Spanish, or Spanish-language product/documentation text.
```

With:

```
Ask a subagent to produce non-English output only when its output is intended to be pasted directly to the user in that language, or matches the target context language for PR/comments/replies.
```

**4. `skills/comment-writer/SKILL.md`** — Remove Spanish examples:

In the "Match target context language" rule, replace:

```
Spanish issue/thread -> Spanish comment, English issue/thread -> English comment
```

With:

```
match the language of the issue or thread
```

And remove `For Spanish comments, use neutral/professional Spanish...`.

**Note:** All four files get overwritten on `pi update`. Re-apply after each update.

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

### Install Remaining Extensions

```bash
# Session activity logger — writes structured markdown to <project>/.pi/session-log/
pi install git:github.com/tavasti/pi-session-logger
```

**permission-gate.ts** — not needed. gentle-pi's built-in runtime safety guards (`gentle-ai.ts`) already block dangerous commands (`rm -rf /`, `git reset --hard`, `chmod -R 777`, etc.) and sensitive paths (`.ssh`, `.env`, `.aws/credentials`).

## Verify

### Check packages in settings.json

```bash
cat ~/.pi/agent/settings.json | jq '.packages'
```

Expected packages (in order — **pi-ai must be first**):

```
npm:@earendil-works/pi-ai
npm:pi-web-access
git:github.com/tavasti/pi-capitals-context.git
git:github.com/tavasti/pi-loop-police.git
git:github.com/k0valik/pi-blackhole.git
npm:gentle-pi
npm:pi-subagents-j0k3r
npm:pi-intercom
npm:pi-mcp-adapter
npm:gentle-engram
npm:pi-lens
npm:@juicesharp/rpiv-todo
npm:@juicesharp/rpiv-ask-user-question
npm:pi-btw
git:github.com/tavasti/pi-session-logger
```

### Check all config files exist

```bash
# Run this — every line should say "OK"
for f in \
  ~/.pi/web-search.json \
  ~/.pi/agent/pi-blackhole/pi-blackhole-config.json \
  ~/.pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json \
; do
  test -f "$f" && echo "OK: $f" || echo "MISSING: $f"
done
```

### Check gentle-engram + Engram binary

```bash
# Engram binary must be on PATH
which engram && echo "OK: engram binary found" || echo "MISSING: engram binary"

# Engram MCP config (created by pi-engram init)
test -f ~/.pi/agent/settings.json && echo "OK: settings.json exists" || echo "MISSING: settings.json"
```

### Restart pi and verify commands

- `/gentle:status` — check gentle-pi package, SDD assets, OpenSpec, model config
- `/gentle:doctor` — read-only diagnostics
- `/gentleman:persona` — switch persona (gentleman / neutral)
- `/sdd-init` — bootstrap openspec/config.yaml
- `/session-log` command works
- `todo` tool and `/todos` command available (from rpiv-todo)
- `/caps` command available (from pi-capitals-context)
- `/handoff <text>` command available

## Troubleshooting

**Cannot find module .../pi-ai/dist/index.js/compat** — pi too old. Run `pi update` and restart.

**Cannot find module @earendil-works/pi-ai** — install pi-ai first, then the affected packages. If pi won't start, temporarily remove `npm:pi-web-access` and `git:github.com/k0valik/pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

**Web search not working** — check `~/.pi/web-search.json` has `workflow: "none"`.

**SDD agents missing** — start Pi normally (not `pi -ns`) so gentle-pi can run `session_start` hooks, or run `/gentle-ai:install-sdd`.

**Persona did not change** — run `/reload` or start a new Pi session.

**Memory tools or /mcp missing** — re-run `pi-engram init` and check `/gentle:status`.

**gentle-engram installed but Engram unavailable** — the Engram binary must be provisioned separately. Run `engram setup pi` or reinstall via `gentle-ai install --agent pi`.

## Reference

### Gentle-Pi Commands

| Command | Purpose |
| --- | --- |
| `/gentle:status` | Check package, SDD assets, OpenSpec, model config |
| `/gentle:doctor` | Read-only diagnostics |
| `/gentle:sdd-preflight` | Run or reuse session SDD preflight |
| `/sdd-init` | Create or refresh openspec/config.yaml |
| `/gentleman:persona` | Switch persona (gentleman / neutral) |
| `/gentleman:models` | Assign models to SDD/custom agents |
| `/gentle:banner` | Configure startup banner |

### Kept Commands (from previous setup)

| Command | Purpose |
| --- | --- |
| `/todos` | View todos (rpiv-todo) |
| `/caps` | Toggle CAPS context files |
| `/session-log` | Open latest session log |
| `/handoff <text>` | Transfer context to new session (manual, via agent) |
| `/loop-police` | Check loop detection |
| `/loop-police set KEY=VAL` | Tune loop detection live |

### Work Routing

gentle-pi routes work through the smallest safe workflow:

| Request shape | Workflow |
| --- | --- |
| Small, clear, local edit | Inline direct work |
| Unknown codebase area or context-heavy investigation | Focused subagent delegation |
| Large, ambiguous, architectural, or high-review-risk change | SDD/OpenSpec flow |

### Memory

gentle-engram provides persistent memory via Engram. Tools: `mem_save`, `mem_search`, `mem_context`. Session memory is managed automatically — the agent saves decisions, discoveries, and bug fixes across sessions.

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
