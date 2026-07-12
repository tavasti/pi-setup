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

`summarize.ts` was hardcoded to `openai/gpt-5.2` — requires an OpenAI API key and pays per call. Functionally identical to just typing "summarize" to the agent, only with a prettier viewer. Removed.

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

Add API keys if needed: `openaiApiKey`, `braveApiKey`, `exaApiKey`, `perplexityApiKey`, `geminiApiKey`.

### `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`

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

### `~/.pi/agent/extensions/session-logger.ts` — Session Activity Logger

Writes structured markdown logs to `<project>/.pi/session-log/`. Captures: user prompts, assistant thinking blocks, tool calls with results. Zero LLM cost.

```typescript
/**
 * Session Logger — lightweight session activity logger.
 *
 * Hooks into pi lifecycle events and writes structured markdown logs
 * to `<project>/.pi/session-log/`. Captures:
 * - User prompts
 * - Assistant thinking blocks
 * - Tool calls with arguments and (truncated) results
 *
 * No LLM calls — pure text extraction, zero token cost.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { mkdirSync, appendFileSync } from "node:fs";
import { join } from "node:path";

const LOG_DIR = ".pi/session-log";
const MAX_TOOL_OUTPUT = 1000;

function ts(d: Date = new Date()): string {
  return d.toISOString().replace(/T/, " ").replace(/\.\d+/, "");
}

function escapeMd(text: string): string {
  return text.replace(/\\/g, "\\\\").replace(/`/g, "\\`");
}

function getThinkingBlocks(content: unknown): string[] {
  if (!Array.isArray(content)) return [];
  return content
    .filter((b: any) => b?.type === "thinking" && b.thinking)
    .map((b: any) => String(b.thinking));
}

function getTextBlocks(content: unknown): string[] {
  if (!Array.isArray(content)) return [];
  return content
    .filter((b: any) => b?.type === "text" && b.text)
    .map((b: any) => String(b.text));
}

function getToolCalls(content: unknown): any[] {
  if (!Array.isArray(content)) return [];
  return content.filter((b: any) => b?.type === "toolCall");
}

function formatToolResult(result: unknown): string {
  if (!result) return "";
  if (Array.isArray(result)) {
    const parts = result
      .filter((b: any) => b?.type === "text" && b.text)
      .map((b: any) => String(b.text));
    const text = parts.join("\n");
    return text.length > MAX_TOOL_OUTPUT
      ? text.slice(0, MAX_TOOL_OUTPUT) + "\n... [truncated, " + text.length + " chars total]"
      : text;
  }
  const text = typeof result === "string" ? result : JSON.stringify(result, null, 2);
  return text.length > MAX_TOOL_OUTPUT
    ? text.slice(0, MAX_TOOL_OUTPUT) + "... [truncated]"
    : text;
}

function appendLog(logFile: string, line: string): void {
  try {
    const dir = logFile.substring(0, logFile.lastIndexOf("/"));
    mkdirSync(dir, { recursive: true });
    appendFileSync(logFile, line + "\n");
  } catch (err: unknown) {
    console.error("[session-logger] write error:", err);
  }
}

export default function (pi: ExtensionAPI) {
  let cwd: string = "";
  let logFile: string = "";

  pi.on("session_start", async (_event, _ctx) => {
    cwd = process.cwd();
    const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
    logFile = join(cwd, LOG_DIR, `${stamp}.md`);

    const header = [
      `# Session Log — ${ts()}`,
      ``,
      `**Directory:** \`${cwd}\``,
      ``,
      `---`,
      ``,
    ].join("\n");

    appendLog(logFile, header);
  });

  pi.on("before_agent_start", async (event, _ctx) => {
    const prompt = event.prompt || "(empty)";
    const entry = [
      ``,
      `## 💬 Prompt (${ts()})`,
      ``,
      escapeMd(prompt),
      ``,
    ].join("\n");
    appendLog(logFile, entry);
  });

  pi.on("message_end", async (event, _ctx) => {
    if (event.message?.role !== "assistant") return;
    const content = event.message.content;

    const thinking = getThinkingBlocks(content);
    const text = getTextBlocks(content);
    const toolCalls = getToolCalls(content);

    const parts: string[] = [];

    if (thinking.length > 0) {
      parts.push(`### 🧠 Thinking (${ts()})`);
      parts.push("```");
      parts.push(thinking.join("\n"));
      parts.push("```");
    }

    if (text.length > 0) {
      parts.push(`### 📝 Response (${ts()})`);
      parts.push(text.join("\n"));
    }

    if (toolCalls.length > 0) {
      parts.push(`### 🔧 Tool Calls (${ts()})`);
      for (const tc of toolCalls) {
        const args = typeof tc.arguments === "string"
          ? tc.arguments
          : JSON.stringify(tc.arguments, null, 2);
        parts.push(`- \`${tc.name}\`: \`${escapeMd(args.slice(0, 300))}\``);
      }
    }

    if (parts.length > 0) {
      appendLog(logFile, "\n" + parts.join("\n") + "\n");
    }
  });

  pi.on("tool_execution_end", async (event, _ctx) => {
    const output = formatToolResult(event.result);
    const isError = event.isError ? " ⚠️ ERROR" : "";
    const argsSummary = JSON.stringify(event.args ?? {}, null, 2).slice(0, 200);

    const entry = [
      `### 🔧 ${event.toolName}${isError} (${ts()})`,
      ``,
      `**Args:** \`\`\`json`,
      escapeMd(argsSummary),
      `\`\`\``,
      ``,
    ];

    if (output && output.trim()) {
      entry.push(`**Output:**`);
      const outLines = output.split("\n");
      entry.push("```");
      entry.push(outLines.join("\n"));
      entry.push("```");
    }

    entry.push("");
    appendLog(logFile, entry.join("\n"));
  });

  pi.on("session_shutdown", async (event, _ctx) => {
    const footer = [
      ``,
      `---`,
      ``,
      `## Session Ended (${ts()})`,
      ``,
      `**Reason:** ${event.reason ?? "unknown"}`,
      ``,
    ].join("\n");
    appendLog(logFile, footer);
  });

  pi.registerCommand("session-log", {
    description: "Open the latest session log file",
    handler: async (_args, ctx) => {
      try {
        const logDir = join(cwd || process.cwd(), LOG_DIR);
        const { execSync } = await import("node:child_process");
        const files = execSync(
          `ls -1t "${logDir}" 2>/dev/null | head -5`
        )
          .toString()
          .trim()
          .split("\n")
          .filter(Boolean);

        if (files.length === 0) {
          ctx.ui.notify("No session logs found", "warning");
          return;
        }

        const latest = join(logDir, files[0]);
        ctx.ui.notify(`Latest log: ${latest}`, "info");

        const { readFileSync } = await import("node:fs");
        const content = readFileSync(latest, "utf-8");
        pi.appendEntry("assistant", content);
      } catch (err: unknown) {
        ctx.ui.notify(
          `Error: ${err instanceof Error ? err.message : String(err)}`,
          "error"
        );
      }
    },
  });
}
```

### Other hand-written extensions (copy from this pi-setup repo)

Place in `~/.pi/agent/extensions/`:

- `handoff.ts` — Context transfer to new focused sessions
- `permission-gate.ts` — Dangerous command confirmation
- `plan-mode/index.ts` + `plan-mode/utils.ts` — Read-only exploration mode
- `todo.ts` — Todo management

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
```

### Check all config files exist

```bash
# Run this — every line should say "OK"
for f in \
  ~/.pi/web-search.json \
  ~/.pi/agent/pi-blackhole/pi-blackhole-config.json \
  ~/.pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json \
  ~/.pi/agent/extensions/pi-continue.json \
  ~/.pi/agent/extensions/session-logger.ts \
  ~/.pi/agent/extensions/handoff.ts \
  ~/.pi/agent/extensions/permission-gate.ts \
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

## Troubleshooting

**Cannot find module .../pi-ai/dist/index.js/compat** — pi too old. Run `pi update` and restart.

**Cannot find module @earendil-works/pi-ai** — install pi-ai first, then the affected packages. If pi won't start, temporarily remove `npm:pi-web-access` and `git:github.com/k0valik/pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

**Web search not working** — check `~/.pi/web-search.json` has `workflow: "none"`, add API keys if needed.

## Reference

### Key Commands

| Command | Purpose |
|---|---|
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
| `/handoff <text>` | Transfer context to new session |

### pi-memory

Cross-session memory, plain markdown in `~/.pi/agent/memory/`. 5 tools: `memory_write`, `memory_read`, `scratchpad`, `memory_search` (qmd required), `memory_status`. Exit summary on `/quit` or `ctrl-d` (not `ctrl-c`). Optional semantic search via `qmd` CLI.

### session-logger

Writes `<project>/.pi/session-log/YYYY-MM-DDTHH-mm-ss.md` with prompts, thinking, tool calls. `/session-log` opens latest.
