# Pi Installation Guide

This document describes what to install and configure on a headless computer. Pi is already installed — do these steps inside a running Pi session.

## Headless Setup

### Web Search Configuration

Create `~/.pi/web-search.json` for headless operation:

```json
{
  "workflow": "none"
}
```

This disables the interactive curator browser. No display required.

**API Keys (optional)** - Add to `~/.pi/web-search.json`:

```json
{
  "workflow": "none",
  "openaiApiKey": "sk-...",
  "braveApiKey": "BSA_...",
  "exaApiKey": "exa-...",
  "perplexityApiKey": "pplx-...",
  "geminiApiKey": "AIza..."
}
```

Without API keys, Exa MCP works with zero configuration.

### Optional Dependencies

For video frame extraction (YouTube and local videos):

```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg
```

For YouTube stream handling:

```bash
npm install -g yt-dlp
# or
brew install yt-dlp
```

## Remove Old Packages

If migrating from a previous setup, remove `pi-auto-continue` (replaced by `pi-goal-pro`):

```bash
pi uninstall npm:@latent-variable/pi-auto-continue
```

Also remove `npm:@latent-variable/pi-auto-continue` from `~/.pi/agent/settings.json` if it's still listed.

## Install Packages

Run these inside Pi:

```bash
# pi-ai is a required peer dependency of pi-web-access and pi-blackhole.
# `pi install` does NOT install peer dependencies automatically.
pi install npm:@earendil-works/pi-ai

# Web search, content extraction, GitHub cloning, video understanding
pi install npm:pi-web-access

# Mid-turn continuation for context overflow
pi install npm:pi-continue

# Goal-driven autonomous continuation (replaces pi-auto-continue)
pi install npm:pi-goal-pro

# Loop detection and breaking (fork with TOOL_CALL_REPEAT_MIN)
pi install git:github.com/tavasti/pi-loop-police.git

# Compaction + observational memory
pi install git:github.com/k0valik/pi-blackhole.git

# ALL_CAPS context file injection
pi install npm:pi-capitals-context
```

### Verify

```bash
# Check installed packages
cat ~/.pi/agent/settings.json | jq '.packages'
```

## Create Custom Extensions

These are hand-written extensions that go in `~/.pi/agent/extensions/`:

### handoff.ts — Context Transfer

Transfers context to a new focused session instead of lossy compaction. Extracts what matters for your next task and creates a new session with a generated prompt.

```
# Usage:
/handoff now implement this for teams as well
/handoff execute phase one of the plan
```

The generated prompt appears as a draft in the editor for review/editing.

### permission-gate.ts — Dangerous Command Confirmation

Prompts for confirmation before running dangerous bash commands (`rm -rf`, `sudo`, `chmod 777`). In headless mode, dangerous commands are blocked by default.

### plan-mode/ — Read-Only Exploration Mode

Read-only mode for safe code analysis. Only read-only tools available. Extracts numbered plans from `Plan:` sections and tracks execution with `[DONE:n]` markers.

```
/plan            # Toggle plan mode
/todos           # Show plan progress
```

Safe commands in plan mode: `cat`, `head`, `grep`, `find`, `ls`, `git status`, `git log`, `git diff`, etc.
Blocked: `rm`, `mv`, `cp`, `mkdir`, `git add`, `git commit`, `npm install`, `sudo`, `vim`, etc.

### summarize.ts — Conversation Summarization

Summarizes conversation history into a structured format. Extracts text and tool calls from session entries.

### todo.ts — Todo Management

Manages a todo list with state stored in tool result details. Survives branching — when you branch, the todo state is automatically correct for that point in history.

```
/todos              # View the list
# LLM can call the todo tool: list, add (text), toggle (id), clear
```

## Configure Packages

### pi-blackhole

Create `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`:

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

### pi-loop-police

Edit `~/.pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json`:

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

These values are raised high to avoid false positives on legitimate iterative work (debugging, code analysis, repeated file reads). With a local LLM and cheap tokens, it's better to let the agent run than to stop it prematurely. `TOOL_CALL_REPEAT_MIN: 8` allows the same tool call 7 times before flagging — needed when testing scripts that must be run multiple times.

You can also tune live without restart:
```
/loop-police set FILE_READ_LIMIT=30 STAGNATION_WINDOW=8 SEARCH_EXPAND_LIMIT=8 TOOL_CALL_REPEAT_MIN=8
```

### pi-continue

Edit `~/.pi/agent/extensions/pi-continue.json`:

```json
{
  "enabled": true,
  "midRunGuardEnabled": true,
  "continuationArtifactMode": "always",
  "showAfterCompact": true
}
```

### pi-goal-pro

No config file needed — defaults work. Optional tuning at the top of `~/.pi/agent/extensions/pi-goal-pro/index.ts`:

| Setting | Default | Description |
|---|---|---|
| `maxAutoTurns` | 25 | Max auto-continue turns before auto-pause |
| `noProgressTokenThreshold` | 50 | Output tokens below this = "no progress" |
| `maxNoProgressTurns` | 2 | Consecutive no-progress turns before auto-pause |
| `minContinueIntervalMs` | 3000 | Debounce interval between continuations |

Key feature: typing a message automatically suspends auto-continuation. If you see the agent doing something wrong, just type guidance — it won't override you with another "continue".

## Start Autonomous Work

```bash
# Set a goal and start working
/goal Refactor the auth module to use JWT with proper error handling

# With optional limits (not required for local LLM)
/goal Refactor the auth module --tokens 100k --max-turns 30

# Pause the goal (or just type a message — auto-suspends)
/goal pause

# Resume later
/goal resume

# Check status
/goal status
/continue status
/loop-police
```

Typing any message automatically suspends auto-continuation. The agent processes your input, then waits instead of kicking another "continue".

## Troubleshooting

**Failed to load extension: Cannot find module @earendil-works/pi-ai**

`pi-web-access` and `pi-blackhole` need `@earendil-works/pi-ai` as a peer dependency, but `pi install` doesn't install peer deps automatically.

Fix: install pi-ai first, then the affected packages:
```bash
pi install npm:@earendil-works/pi-ai
pi install npm:pi-web-access
pi install git:github.com/k0valik/pi-blackhole.git
```

If Pi won't start at all, temporarily remove `npm:pi-web-access` and `git:github.com/k0valik/pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

**Web search not working:**
- Check `~/.pi/web-search.json` has `workflow: "none"`
- Add API keys if needed

**Pi stops after loop detection:**
- Set a goal with `/goal <text>` — the agent will auto-continue until the goal is complete
- If no-progress detection triggers, resume with `/goal resume`

**Goal auto-pauses unexpectedly:**
- Check `/goal status` — may be no-progress detection (agent generating very little output)
- Resume with `/goal resume` or investigate why the agent is stuck

**Goal doesn't stop when task is done:**
- The agent must call `update_goal({ status: "complete", evidence: "..." })` to mark done
- If it doesn't, manually type `/goal done` or `/goal pause`

## Summary

### Packages to Remove (if migrating)

```bash
# Old auto-continue (replaced by pi-goal-pro)
pi uninstall npm:@latent-variable/pi-auto-continue

# Original loop-police (replaced by fork with TOOL_CALL_REPEAT_MIN)
pi uninstall git:github.com/sebaxzero/pi-loop-police.git
```

### Packages to Install

```bash
pi install npm:@earendil-works/pi-ai
pi install npm:pi-web-access
pi install npm:pi-continue
pi install npm:pi-goal-pro
pi install git:github.com/tavasti/pi-loop-police.git
pi install git:github.com/k0valik/pi-blackhole.git
pi install npm:pi-capitals-context
```

### Files to Create/Configure

```
~/.pi/web-search.json                        # workflow: "none"
~/.pi/agent/extensions/handoff.ts            # context transfer
~/.pi/agent/extensions/permission-gate.ts    # dangerous command gate
~/.pi/agent/extensions/plan-mode/index.ts    # read-only exploration
~/.pi/agent/extensions/plan-mode/utils.ts    # plan mode utilities
~/.pi/agent/extensions/summarize.ts          # conversation summary
~/.pi/agent/extensions/todo.ts               # todo management
~/.pi/agent/extensions/pi-continue.json      # pi-continue config
~/.pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json
~/.pi/agent/pi-blackhole/pi-blackhole-config.json
```

### Key Commands

```bash
/goal <objective>                        # Set goal and start autonomous work
/goal status                             # Check goal progress
/goal pause                              # Pause (or just type a message — auto-suspends)
/goal resume                             # Resume paused goal
/goal clear                              # Clear goal
/continue status                         # Check continuation
/loop-police                             # Check loop detection
/loop-police set KEY=VAL                 # Tune loop-police live
/plan                                    # Toggle plan mode
/todos                                   # View todos
```
