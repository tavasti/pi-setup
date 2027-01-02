# Fix Continue State — Session Dump (2026-07-01)

## Decisions Made (Node.js prerequisite — fresh-machine install failure)

**Problem**: On a new computer with no Node.js, `install.py` failed in `phase_install_pi()`: `pi.dev/install.sh` preflight requires Node ≥ 22.19.0 + npm, and its Node-install fallback is gated on `/dev/tty` — but `install.py` runs the installer under `setsid` (no controlling terminal, to make prompts take defaults), so it aborted with "No terminal detected". `phase_prerequisites()` only checked python3/pipx, so this was masked on machines that already had Node (nvm).

**Fix** (`install.py`): new `phase_ensure_node()` in Prerequisites, before the `setsid` installer (Pi installer stays non-interactive): missing Node → standalone Node 22.x tarball to `~/.local/share/pi-node` (checksum-verified, no sudo, PATH prepended in-process); existing too-old Node → prompt: [1] standalone alongside (default), [2] abort, [3] upgrade in place (apt/brew/apk, re-checked); `--install-node-standalone` skips the prompt; non-tty + too-old Node aborts with instructions. `verify.py` gained `check_node()` (node ≥ 22.19.0 + npm, standalone preferred). Docs updated in `doc/INSTALL_REFERENCE.md` / `doc/troubleshooting.md`. Note: distro `apt` Node 20.x is below the floor.

## Decisions Made (install.py — compact-recovery JSON band-aid removed)

`install.py` had a `_fix_compact_recovery_json()` function that regex-patched a missing comma in `pi-compact-recovery`'s `extensions/compact-recovery.json` after every install. Root cause: the syntax bug was committed in our own plugin repo (`6a76c75`), so every clean deploy from GitHub checked out invalid JSON and the installer patched the deployed copy.

- Fix went to the proper place: committed/pushed to `tavasti/pi-compact-recovery` (now `02514f6`, valid JSON, updated message)
- Removed `_fix_compact_recovery_json()` and its call from `install.py`
- Redeployed package cleanly: `pi uninstall` + `pi install` → fresh clone at `02514f6`, git-clean, JSON valid
- Verified: `install.py` + `verify.py` → 35/35 PASS

## Decisions Made (2026-12-23 — Benchmark/compaction test tooling removed)

Benchmarking was done extensively elsewhere; the local harness and compaction tests are obsolete:

- Removed: `benchmark_harness.py`, `test_compaction.py`, `test_compaction_recall.py`, `test-compaction-recall-spec.md`, `isolated-worker-config-spec.md`, `doc/automated-testing.md` (tracked), and generated dirs `benchmark-data/`, `sample-sessions/`, `test-output/`
- `test_pi.py` KEPT — still the RPC installation verification tool used by the dev workflow
- `.gitignore` extended: runtime state (`.pi/`, `.pi-lens/`), Python tooling (`__pycache__/`, `*.egg-info/`, `.venv/`), generated output (now-deleted `benchmark-data/`, `sample-sessions/`, `test-output/`, plus `tmp/`)

## Decisions Made (2026-12-23 — Managed Pi Installer + Built-in MCP Migration)

### Migrated pi installation from npm-global to the managed installer

**Problem**: pi 1.11 warns that npm-global installs do not pin transitive dependencies and recommends the managed installer. install.py previously installed via `npm install -g @earendil-works/pi-coding-agent`.

**Fix**:

- `install.py` `phase_install_pi()` now runs `curl -fsSL https://pi.dev/install.sh | sh`. The installer detects a legacy npm pi (`npm_owns_existing_pi`), runs a **migrate** action: removes the npm install, installs pinned deps under `~/.pi/agent/install/`, launcher at `~/.pi/agent/bin/pi`, offers PATH update. Non-tty runs continue with the default action.
- New `is_managed_pi_install()` checks the marker `~/.pi/agent/install/managed-install.json`; skips re-running the installer when already managed.
- The installer has no `--yes` flag, but all its prompts ("choose an action", "add to PATH", "start pi now?") are gated on `/dev/tty`. install.py runs it as `setsid sh -c 'curl -fsSL https://pi.dev/install.sh | sh'` — no controlling terminal, so the installer takes the default action (migrate/install) fully non-interactively. install.py then warns if `~/.pi/agent/bin` is not on PATH. On systems without `setsid` (macOS) it stays interactive with the default action on Enter.
- `find_pi_binary()` now checks `~/.pi/agent/bin/pi` first.
- `verify.py` added a "pi managed install" check (marker file required).
- `pi update` / `pi update --extensions` phases unchanged — now fully supported by the managed install.

### Migrated MCP from pi-mcp-extension to pi's built-in MCP (builtin:mcp)

**Problem**: pi ≥ 1.11 ships `builtin:mcp`. `npm:pi-mcp-extension` registers `/mcp` and shadows the built-in, producing a startup warning. pi docs recommend only one.

**Decision**: adopt the built-in; remove `npm:pi-mcp-extension`.

- `install.py`: package removed from INSTALL_PACKAGES, added to UNINSTALL_PACKAGES (auto-uninstalls on existing setups and is cleaned from settings.json).
- `mcp.json` rewritten in built-in format: no `settings`/`toolPrefix`/`transport`/`lifecycle`; stdio inferred from `command`; `timeout: 30` (seconds); `description` added. Servers connect in the background at session start (eager equivalent).
- **Tool names change**: `mcp_memorywiki_memory_*` → `mcp__memorywiki_memory__*` (built-in names tools `mcp__<server>__<tool>`, `-` sanitized to `_`). No settings/agent/subagent config hardcoded the old names — docs-only impact.
- `verify.py`: mcp.json structure check now rejects legacy fields and requires `command`+`args`; EXPECTED_PACKAGES drops pi-mcp-extension, DEPRECATED_PACKAGES adds it.
- `test_install.py`: packages count expectation 15 → 14.
- Docs updated: INSTALL_REFERENCE.md (prerequisites, uninstall list, no-MCP-package note, MemoryWiki section, mcp.json example, `pi mcp list` check), reference.md, troubleshooting.md.

**Why keep MemoryWiki**: usage has been light (2 session summaries, 0 crystallized memories) but MemoryWiki is the only cross-session persistent knowledge layer; MCP in this setup exists solely for it. Keeping it, just on the built-in transport.

**Verification for the user**: run `python3 install.py` (migrates pi + removes pi-mcp-extension + rewrites mcp.json), then `python3 verify.py`, then `pi mcp list` (memorywiki-memory should connect with its tool list), and confirm the `builtin:mcp` warning is gone from pi startup.

## Decisions Made (2026-09-13 — pip --break-system-packages in permission-gate)

### Added `pip --break-system-packages` to permission-gate dangerous patterns

**Problem**: `pip --break-system-packages` bypasses Python's PEP 668 externally-managed-environment protection. In headless mode (no UI for confirmation), this should be blocked just like `sudo` or `rm -rf`.

**Fix**: Added `/\bpip\b.*--break-system-packages/i` to the `dangerousPatterns` array in `permission-gate.ts`. Matches `pip` (with word boundary) followed by `--break-system-packages` anywhere in the command, allowing for intervening options like `pip install --break-system-packages pkg`.

**Files changed**:

- `permission-gate.ts` — added patterns to `dangerousPatterns`
- `verify.py` — added per-pattern checks for all 5 dangerous patterns (rm -rf, sudo, chmod 777, pip --break-system-packages, git clean)
- `doc/INSTALL_REFERENCE.md` — updated permission-gate description to list all 5 blocked commands

### Also added `git clean` to permission-gate dangerous patterns

**Problem**: `git clean` removes untracked files — can cause data loss in headless mode with no confirmation.

**Fix**: Added `/\bgit\s+clean\b/i` to `dangerousPatterns`. Matches `git clean` (with word boundary) followed by any options, e.g. `git clean -fd`, `git clean -ffdx`.

## Context

We are reviewing and improving the Pi agent setup defined in:

- `install.md` — headless Pi installation guide
- `gentleman-install.md` — experimental gentle-pi setup

## Decisions Made (2026-09-01 — contextWindow Override Ruled Out)

### modelOverrides block in settings.json was a misdiagnosis — removed

**Re-investigation (pi 0.84.4)**: The 2026-07-28 "contextWindow Override" decision below was wrong.

- pi **does** read `contextWindow` from `~/.pi/agent/models.json` when building the runtime model object: `dist/core/provider-composer.js` — `contextWindow: definition.contextWindow ?? 128000` (default 128000, not 0). Same logic in the CLI bundle (`dist/bundle/chunks/chunk-OMWWHBTG.js`).
- **Nothing reads `providers` from settings.json.** Exhaustive grep of the pi CLI bundle: all `.providers` references are models.json handling (ModelConfig class, refresh options). `modelOverrides` is a models.json feature (docs/models.md), never a settings.json feature.
- Empirical proof: `pi --list-models aivo` shows all models with exactly the models.json values, including `Qwen3.8-27B-default = 146.5K` which has no override entry.
- Compaction (`shouldCompact` → `tokens > contextWindow - reserveTokens`, `dist/core/agent-session.js`) uses the runtime model object, so it works from models.json values alone.

**Conclusion**: the `providers.aivo.modelOverrides` block in `~/.pi/agent/settings.json` was dead config — never applied, could never have fixed compaction. The compaction problems chased around 2026-07-28/29 had other causes (see pi-blackhole token-estimation fix, 2026-07-29).

**Action (2026-09-01)**:

- Removed `providers.aivo.modelOverrides` from `~/.pi/agent/settings.json`
- `install.md`: removed the "Model contextWindow override (workaround for Pi bug)" section, added explicit removal step for machines that have the block, replaced the "Check modelOverrides are set" verify step with a `pi --list-models` sanity check
- `doc/automated-testing.md`: corrected the false "Model Configuration" claim
- The 2026-07-28 entry below is kept for history but is SUPERSEDED

## Decisions Made (2026-08-09 — isContextOverflow Patch Review)

### Issue #7020 fixed upstream in v0.84.0

**Finding**: [GitHub #7020](https://github.com/earendil-works/pi/issues/7020) ("Sometimes Pi doesn't continue after compaction") was closed and fixed by davidbrai on 2026-08-03, shipped in v0.84.0 (Aug 6).

**Upstream fix**: Added `isRecoverableLength()` function that detects when `stopReason="length"` output ended below the model's intended limit and triggers compact-and-retry. This covers the same cases as our local `agent-session.js` patch.

**Action**: Updated `install.md` to:

- Note the patch is obsolete for v0.84.0+
- Add `~/.local/share/pi-node/` to patch script paths (for hosts where pi installs there instead of `~/.nvm/`)

**Current pi version**: 0.84.1 — patch no longer needed on this host.

### brace-expansion vulnerability in pi-lens

**Finding**: `npm audit` reports 1 high severity vulnerability: `brace-expansion@5.0.7` via `pi-lens → minimatch@10.2.5`. Two CVEs: DoS via unbounded expansion (GHSA-mh99-v99m-4gvg) and unbounded intermediate arrays (GHSA-rgw5-rvv9-x895).

**Decision**: Wait for pi-lens to update. Pi core already fixed its own brace-expansion in v0.84.0. It's a DoS (not RCE) and pi-lens's minimatch usage is low-risk for hitting the exploit.

## Decisions Made (2026-08-02 — SSH Remote Incident)

### pi-blackhole remote changed to SSH by AI assistant

**Problem**: `pi update --extensions` failed with `git@github.com: Permission denied (publickey)` on pi-compact-recovery. pi-blackhole remote was also SSH.

**Root cause**: During session `2026-07-30T06-52-34.md`, the AI assistant tried to push a fix to the tavasti/pi-blackhole fork. HTTPS push failed (no git credentials), so it ran `git remote set-url origin git@github.com:tavasti/pi-blackhole.git` to try SSH instead. The push still failed, but the remote URL was permanently changed from HTTPS to SSH.

**Fix applied**:

1. `git remote set-url origin https://github.com/tavasti/pi-blackhole.git` — restored HTTPS remote
2. Added `[url "https://github.com/"] insteadOf = git@github.com:` to `~/.gitconfig` — rewrites any SSH GitHub URLs to HTTPS
3. Strengthened `WORKING_WITH_THIS.md` with HARD RULES: no software development under `~/.pi/`

**Why pi used SSH for updates**: `pi update --extensions` uses the existing `origin` remote from local clones (via `git fetch origin`), not the URL from `settings.json`. The SSH remote persisted from the AI's failed push attempt.

## Decisions Made (2026-07-29 — pi-blackhole Token Estimation Fix)

### pi-blackhole forked to fix compaction threshold underestimation

**Problem**: pi-blackhole auto-compaction never fired proactively. It always hit Pi's hard limit (84,501) instead of the configured threshold (81,000).

**Root cause**: `rawTokensSinceLastCompaction()` used `text.length / 4` estimation for all tokens. Debug log proved: estimated 43,922 vs actual 84,501 — less than half the real usage. Pi's own `estimateContextTokens()` reads actual `promptTokens` from model response metadata and is accurate.

**Fix**: Modified `src/om/ledger/progress.ts` to find the last assistant message with `usage` metadata and use `usage.totalTokens` as the context estimate. Trailing messages after that point still use chars/4 (tiny fraction). This matches Pi's own approach.

**Files changed**:

- `src/om/tokens.ts` — added `hasUsageData()`, `getUsageTokens()` helpers, imported `calculateContextTokens`
- `src/om/ledger/progress.ts` — `rawTokensSinceLastCompaction()` now uses actual usage when available

**Related issues**: Pi #2068 (413 errors from wrong estimates), #6879 (compaction never triggers), OpenClaw #70052 (CJK underestimation — same chars/4 root cause)

**Fork**: Will be created as `github.com/tavasti/pi-blackhole` with a PR to upstream `k0valik/pi-blackhole`.

## Decisions Made (2026-07-28 — contextWindow Override)

**SUPERSEDED (2026-09-01): this diagnosis was wrong — pi reads `contextWindow` from models.json (default 128000) and never reads `providers` from settings.json; the modelOverrides block was dead config. See 2026-09-01 entry above.**

### Model contextWindow override in settings.json

**Problem**: Pi does not read `contextWindow` from `~/.pi/agent/models.json` when building the runtime model object. The field exists in `models.json` with correct per-model values, but `model.contextWindow` is undefined at runtime, defaulting to 0. This breaks all proactive compaction:

- `shouldCompact`: threshold becomes `0 - 25000 = -25000` (always false)
- `isContextOverflow`: skipped when `contextWindow` is 0 (falsy)
- `model-aware-compaction`: percentage thresholds calculated against 0

**Root cause**: Pi bug — the `contextWindow` field from `models.json` is not passed through to the model instance used by providers. No provider-level default exists.

**Fix**: Add `modelOverrides` to `settings.json` with per-model `contextWindow` values matching `models.json`. Covers all 19 aivo models.

**Files changed**: `~/.pi/agent/settings.json` (added `providers.aivo.modelOverrides`), `gentleman-install.md` (documented the workaround).

## Decisions Made (2026-07-28 — Post-Update Patch Re-application)

### isContextOverflow patch re-applied after `pi update`

**Problem**: After `pi update`, the local `isContextOverflow` patch (GitHub #7020) was lost because files in `node_modules` are overwritten during updates.

**What was found unpatched:**

| File | Location | Status |
| --- | --- | --- |
| `overflow.js` | Global pi-coding-agent (`~/.nvm/.../pi-coding-agent/node_modules/.../overflow.js`) | Unpatched |
| `overflow.js` | Agent-local pi-coding-agent (`~/.pi/agent/.../.pi-coding-agent-QhIbQT86/node_modules/.../overflow.js`) | Unpatched |
| `overflow.js` | Agent-level pi-ai (`~/.pi/agent/npm/node_modules/@earendil-works/pi-ai/dist/utils/overflow.js`) | Unpatched |
| `agent-session.js` | Global pi-coding-agent (`~/.nvm/.../pi-coding-agent/dist/core/agent-session.js`) | Unpatched |

**Note on structure change**: The agent-local pi-coding-agent is now in a hashed directory (`.pi-coding-agent-QhIbQT86`) instead of the plain `pi-coding-agent` name. The global pi-coding-agent lives under nvm (`~/.nvm/versions/node/v25.9.0/lib/node_modules/`). The agent-local `agent-session.js` exists only as a `.map` file — the actual code resolves from the global install.

**Backups**: Saved to `~/.pi/agent/pi-patches-backups/20260728/`

**gentleman-install.md updated**: Patch script now uses `find` with glob patterns to handle hashed directories and the global nvm location.

## Decisions Made (2026-07-26 — De-gentle-pi)

### gentle-pi ecosystem removed

**Context:** Qwen3.6-27B, 85k context. gentle-pi injects ~19KB of prompt every turn (~22% of context window). On a local model, this is significant overhead.

**Investigations completed:**

- Topic A (dependency audit): `tmp/gentle-pi-audit.md` — identified 5 packages to drop, 11 to keep
- Topic B (fork feasibility): `tmp/fork-analysis.md` — recommended against forking; delete unused skills/agents at install time instead
- Topic C (config testing): `tmp/config-testing.md` — supervisor-worker RPC architecture proposed but skipped for now
- SDD replacement: `tmp/sdd-replacement-analysis.md` — pi-sdd-kit is lighter (~966 lines markdown vs 5882 lines TS)

**Packages removed:**

- `gentle-pi` — core orchestrator, ~19KB prompt bloat
- `gentle-engram` — memory tools depend on gentle-pi orchestrator to be useful
- `pi-mcp-adapter` — MCP gateway, no longer needed
- Engram binary (`~/go/bin/engram`) — backing binary for gentle-engram

**Packages kept:**

- `pi-blackhole` — retained for compaction (VCC summaries) and observational memory
- `pi-btw` — side conversation channel, user requested to keep
- All other standalone packages: pi-ai, pi-web-access, pi-loop-police, pi-capitals-context, pi-session-logger, pi-subagents-j0k3r, pi-intercom, pi-lens, rpiv-todo, rpiv-ask-user-question, pi-model-aware-compaction

**Package added:**

- `@felipefontoura/pi-sdd-kit` — SDD replacement (skills-only, manual phase triggering, EARS requirements, .status gating)

**Memory decision:** pi-blackhole retained for memory/compaction. gentle-engram dropped because it needs gentle-pi orchestrator prompting to actually save observations. pi-blackhole's observational memory (observer/reflector/dropper) works independently.

**gentleman-install.md updated** to reflect new target state.

## Decisions Made (2026-07-09 — summarize.ts Removed)

### summarize.ts removed from extensions

**Reason:** Hardcoded to `openai/gpt-5.2` — requires OpenAI API key and pays per call. Functionally identical to just typing "summarize" to the agent, only with a prettier markdown viewer. Not worth the cost or maintenance.

**Removed:** `~/.pi/agent/extensions/summarize.ts`

**install.md updated:**

- Added "Remove summarize.ts" subsection under "Uninstall Old Packages"
- Removed from "Other hand-written extensions" list
- Removed from verification script

## Problems Identified

### Problem 1: Loop-Police False Positives

`pi-loop-police` activates on legitimate iterative work:

- Complex file parsing/analysis where the AI reads the same file multiple times to understand failures
- Iterative coding: write code → run script → analyze failure → fix → run again → repeat
- These are **not loops** — they are legitimate debugging and refinement cycles

**Root cause**: Loop-police is designed for weak reasoning models (Qwen, DeepSeek) that genuinely enter infinite loops. Its defaults are too aggressive for normal iterative work.

### Problem 2: Auto-Continue Is Too Dumb

`@latent-variable/pi-auto-continue` blindly sends "continue" after every turn:

- Continues even when the task is genuinely done
- No intelligence about task completion
- No progress tracking
- No evidence requirements

**Root cause**: It's literally just a timer — no awareness of what the agent is doing.

---

## Loop-Police Tuning (Immediate Fix)

Loop-police has configurable knobs that can be tuned live or persisted:

### Recommended Tuning

| Config Key | Current Default | Recommended | Why |
| --- | --- | --- | --- |
| `FILE_READ_LIMIT` | 4 | **10** | Legitimate debugging reads same file many times |
| `STAGNATION_THRESHOLD` | 0.85 | **0.70** | 85% similarity too tight for iterative work where thinking is naturally similar |
| `STAGNATION_WINDOW` | 4 | **6-8** | Give more turns before flagging stagnation |
| `SEARCH_EXPAND_LIMIT` | 3 | **5-6** | Code analysis naturally searches same patterns across files |
| `PARA_LOOP_THRESHOLD` | 3 | **4-5** | Prevents flagging repeated reasoning in complex analysis |

### How to Apply

Live (no restart):

```
/loop-police set FILE_READ_LIMIT=10 STAGNATION_THRESHOLD=0.70 STAGNATION_WINDOW=6 SEARCH_EXPAND_LIMIT=5
```

Persistent — edit `~/.pi/agent/git/github.com/sebaxzero/pi-loop-police/extensions/loop-police.json`:

```json
{
  "FILE_READ_LIMIT": 10,
  "SEARCH_EXPAND_LIMIT": 5,
  "STAGNATION_WINDOW": 6,
  "STAGNATION_THRESHOLD": 0.70,
  "PARA_LOOP_THRESHOLD": 4
}
```

### Alternative Loop Detection

If loop-police still causes too many false positives even after tuning:

- `apetersson/pi-loop-breaker` — lighter, only tracks repeated tool-call sequences (not thinking text), won't false-positive on reasoning

---

## Auto-Continue Replacement Options

All options researched from GitHub/npm:

### Option A: `pi-goal-pro` (Recommended)

**Package**: `npm:pi-goal-pro`
**GitHub**: <https://github.com/izzzzzi/pi-goal-pro>

**What it does**:

- Set a goal: `/goal Refactor the auth module`
- Agent works autonomously toward the goal
- **Evidence-based completion** — agent must provide concrete proof (tests passing, files created, etc.) before marking done
- **No-progress detection** — auto-pauses if agent generates <50 tokens for 2 consecutive turns
- **Token budgets** — `/goal ... --tokens 100k` caps spending
- **Max turns** — `/goal ... --max-turns 20`
- Agent gets `get_goal` and `update_goal` tools
- User input automatically suspends auto-continuation
- State survives compaction, reloads, and branch navigation

**Commands**:

```
/goal <objective> [--tokens N] [--max-turns N]
/goal status
/goal pause
/goal resume
/goal clear
```

**Config** (in index.ts):

```
maxAutoTurns: 25
noProgressTokenThreshold: 50
maxNoProgressTurns: 2
minContinueIntervalMs: 3000
```

### Option B: `pi-goal-hermes`

**Package**: `npm:@ricoyudog/pi-goal-hermes`
**GitHub**: <https://github.com/ricoyudog/pi-goal-hermes>

**What it does**:

- Uses a **secondary LLM (judge)** to evaluate whether the goal is actually achieved
- The judge decides continue or stop — not a dumb timer
- Inspired by Anthropic's Hermes goal architecture
- Default max turns: 20
- State persists via custom session entries

**Commands**:

```
/goal <text>
/goal status
/goal pause
/goal resume
/goal done
/goal clear
/subgoal <text>   (add acceptance criteria)
```

**Trade-off**: Requires a second model call per turn (judge evaluation), but provides the most intelligent completion detection.

### Option C: `pi-til-done`

**Package**: `npm:pi-til-done`
**GitHub**: <https://github.com/harms-haus/pi-til-done>

**What it does**:

- Todo-based: agent writes tasks via `write_todos`, marks complete via `edit_todos`
- Auto-continues only while incomplete items remain
- **Stops when all todos are done** — not blind
- 3-second countdown before each auto-continue (user can interrupt)
- Circuit breaker at 20 consecutive iterations
- Event-sourced state survives branching

**Tools**: `write_todos`, `list_todos`, `edit_todos`

**Trade-off**: No-config package (all limits hardcoded). Agent must use todo tools (may not do so naturally without prompting).

### Option D: `todo-enforcer`

**Package**: `npm:todo-enforcer`
**GitHub**: <https://github.com/buihongduc132/todo-enforcer>

**What it does**:

- Monitors todo state, injects prompts when agent goes idle with incomplete tasks
- Configurable rule engine (first-match-wins)
- Stagnation detection — stops injecting when stuck
- Exponential backoff on errors
- Template-based prompts with variables (`{{incomplete_count}}`, etc.)
- External command support for dynamic logic

**Trade-off**: Works with existing todo.ts extension. More complex config. 134 tests.

### Option E: `pi-tasks`

**Package**: `npm:pi-tasks`
**GitHub**: <https://github.com/nczz/pi-tasks>

**What it does**:

- **Evidence-gated completion** — agents cannot mark work done without traceable, reproducible proof
- Atomic step decomposition (rejects vague compound steps)
- Compaction-safe resume
- 12 tools for full task lifecycle
- Ordered plan steps, scope drift detection, decision/blocker audit trails

**Trade-off**: Most feature-rich but also most complex. No auto-continuation built-in (it's about execution contracts, not continuation).

### Option F: `Pi-Agent-Goal`

**Package**: `npm:pi-agent-goal`
**GitHub**: <https://github.com/KristjanPikhof/Pi-Agent-Goal>

**What it does**:

- Persistent `/goal` workflows with acceptance criteria
- Agent-drafted goal proposals with interactive review
- Opt-in auto-continuation (not automatic by default)
- Compaction-safe state
- Import context from docs/PRDs

**Trade-off**: More manual — `/goal start` queues one handoff, not automatic background work. Continuation is opt-in via `--goal-continuation` flag.

---

## Comparison Matrix

| Feature | pi-auto-continue (current) | pi-goal-pro | pi-goal-hermes | pi-til-done | todo-enforcer | pi-tasks |
| --- | --- | --- | --- | --- | --- | --- |
| Intelligent stop | ❌ | ✅ evidence | ✅ LLM judge | ✅ todos done | ✅ stagnation | ✅ evidence gates |
| No-progress detection | ❌ | ✅ | ❌ | ❌ | ✅ | ❌ |
| Token budget | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Max turns | ❌ | ✅ | ✅ (20) | ✅ (20) | ✅ (config) | ❌ |
| User input suspends | ❌ | ✅ | ❌ | ✅ (countdown) | ❌ | N/A |
| Compaction survival | N/A | ✅ | ✅ | ✅ | ✅ | ✅ |
| Configurable | ❌ | ✅ | ❌ | ❌ (hardcoded) | ✅ | N/A |
| Complexity | Low | Medium | Medium | Low | High | High |

---

## Recommended New Setup

### Replace `@latent-variable/pi-auto-continue` with `pi-goal-pro`

```bash
# Remove old
# (remove from settings.json packages array)

# Install new
pi install npm:pi-goal-pro
```

### Tune loop-police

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

Note: Uses fork `tavasti/pi-loop-police` which adds `TOOL_CALL_REPEAT_MIN` config to control tool-call loop sensitivity.

### Usage

```
# Start work
/goal Refactor the auth module to use JWT with proper error handling --tokens 100k --max-turns 30

# Check status
/goal status

# Pause if needed
/goal pause

# Resume later
/goal resume
```

### Alternative: If you want LLM-judge evaluation instead of evidence-based

```bash
pi install npm:@ricoyudog/pi-goal-hermes
```

---

## Files in Project

- `install.md` — headless Pi installation guide
- `state.md` — this file (session state dump)

## Decisions Made (2026-07-09)

### Full Install Audit — Missing items fixed

Discovered two items from the install checklist were not actually applied:

1. **`npm:@earendil-works/pi-ai` missing from settings.json** — Package was installed on disk but not listed in `~/.pi/agent/settings.json` packages array. This is critical because `pi-web-access` and `pi-blackhole` depend on it. **Fixed:** Added it as the first entry in the packages array.

2. **`~/.pi/agent/extensions/pi-continue.json` missing** — The hand-created config file was never written. **Fixed:** Created with the config from install.md.

3. **db0 not initialized** — `npx @db0-ai/pi init` had not been run. **Fixed:** Ran init, `db0/index.ts` already existed (was renamed earlier), `db0.sqlite` will be created on first Pi restart.

### install.md Updated with Verification Script

Added an explicit verification section that checks every config file and extension exists, plus a note that `db0.sqlite` is created on first Pi run (not during init). This prevents the same "I followed the instructions but things are missing" problem from happening again.

### db0 Memory — Replaced by pi-memory (2026-07-09)

**Replaced because:** db0's auto-extraction is narrow (~20 regex patterns, catches ~5-10% of useful facts). pi-memory is lighter (zero deps), has proper semantic search via qmd, KV cache optimization, and exit summaries via the main LLM.

**To restore db0** (if ever needed, see "Decisions Made (2026-07-09 — db0 Fork)"):

```bash
rm -rf ~/.pi/agent/extensions/db0
cd /tmp && rm -rf db0-fork
git clone --depth 1 https://github.com/tavasti/db0.git db0-fork
cp -r db0-fork/packages/integrations/pi/src ~/.pi/agent/extensions/db0/
cd ~/.pi/agent/extensions/db0
cat > package.json << 'PKGJSON'
{
  "name": "db0-pi-extension-fork",
  "type": "module",
  "private": true,
  "dependencies": {
    "@db0-ai/core": "^0.3.0",
    "@db0-ai/backends-sqlite": "^0.3.0",
    "typebox": "^1.0.0"
  },
  "pi": { "extensions": ["./index.ts"] }
}
PKGJSON
npm install
```

### pi-memory + qmd — Current memory solution

- **Install:** `pi install npm:pi-memory` + `npm install -g @tobilu/qmd`
- **Storage:** Plain markdown in `~/.pi/agent/memory/` (MEMORY.md, SCRATCHPAD.md, daily/*.md)
- **Tools:** `memory_write`, `memory_read`, `scratchpad`, `memory_search` (qmd required), `memory_status`
- **Exit summary:** On `/quit` or `ctrl-d`, main LLM summarizes decisions/lessons/follow-ups into daily log
- **Context injection:** MEMORY.md + scratchpad + today's/yesterday's daily log injected every turn (capped at 16K chars)
- **KV cache optimization:** Stable snapshot mode — same bytes across turns, doesn't bust llama.cpp prefix cache
- **Search:** Optional `qmd` CLI for keyword (BM25), semantic (vector), and deep (hybrid) search
- **No auto-extraction during session** — relies on agent calling `memory_write` when prompted, plus exit summary
- **Ctrl-c does NOT trigger exit summary** — use `/quit` or `ctrl-d` for the summary to run
- **Lifecycle transitions** (`/reload`, `/new`, `/resume`, `/fork`) skip summary by default (set `PI_MEMORY_SUMMARIZE_TRANSITIONS=1` to change)

## Decisions Made (2026-07-03)

### Session Logger + pi-memory

**Problem**: Pi sessions are stored as JSONL in `~/.pi/agent/sessions/` — hard to read, search, or reference from future sessions. No automatic collection of decisions/discussions into the project directory.

**Chosen**: Two complementary solutions:

1. **session-logger.ts** — lightweight extension, zero LLM cost
   - Hooks: `session_start`, `before_agent_start`, `message_end`, `tool_execution_end`, `session_shutdown`
   - Writes structured markdown to `<project>/.pi/session-log/YYYY-MM-DDTHH-mm-ss.md`
   - Captures: user prompts, assistant thinking blocks, tool calls with args and (truncated) results
   - No summary generation at shutdown (user's LLM is slow: 20-25 t/s)
   - `/session-log` command opens the latest log
   - Location: `~/.pi/agent/extensions/session-logger.ts`

2. **pi-memory** (`npm:pi-memory`) — cross-session memory
   - Plain markdown files in `~/.pi/agent/memory/` (MEMORY.md, SCRATCHPAD.md, daily/*.md)
   - 5 tools: `memory_write`, `memory_read`, `scratchpad`, `memory_search` (qmd required), `memory_status`
   - Exit summary on `/quit` or `ctrl-d` — main LLM extracts decisions/lessons/follow-ups into daily log
   - Context injection: MEMORY.md + scratchpad + daily logs injected every turn (capped at 16K chars)
   - KV cache stable snapshot mode — doesn't bust llama.cpp prefix cache
   - Optional `qmd` CLI for keyword/semantic/deep search
   - No auto-extraction during session — agent calls `memory_write` when prompted

**Why not other memory solutions:**

- **Engram** — most mature (4,200+ stars) but requires Go binary, overkill for multi-device setup
- **pi-hippocampus** — needs local LLM server (Ollama-compatible), 8B+ model. User's max is Qwen3.5-4B on hermo
- **Mem0** — no native Pi integration, requires manual extension writing
- **db0** — replaced by pi-memory. Auto-extraction too narrow (~20 patterns, catches ~5-10% of useful facts)

**Why this combo**: session-logger gives human-readable, git-commitable logs. pi-memory gives plain markdown memory files with optional semantic search. Both are zero-dependency (pi-memory has 0 required deps).

## Decisions Made (2026-07-09 — db0 Fork)

### db0 Extension Forked to Fix Pi 0.80.x API Compatibility

**Problem**: `@db0-ai/pi` v0.3.0 is incompatible with Pi 0.80.x extension API:

- Uses `inputSchema` (JSON schema) — Pi expects `parameters` (TypeBox `TSchema`)
- `execute(args)` — Pi expects `execute(toolCallId, params, signal, onUpdate, ctx)`
- Returns plain string — Pi expects `{ content: [{ type: "text", text: "..." }] }`
- `before_agent_start` returns nothing — Pi expects `{ systemPrompt: "..." }` or `{ message: {...} }`
- `turn_end` reads `content` as string — Pi sends content as array of blocks
- SQLite file never created on first load (only persisted after first write)
- `union`/`literal` schema format not supported by Pi — must use `Type.String({ enum: [...] })`

**Fix**: Forked upstream `db0-ai/db0` monorepo to `github.com/tavasti/db0`. Fix merged into `main` branch.

**Install** (from `install.md`):

```bash
rm -rf ~/.pi/agent/extensions/db0
cd /tmp && rm -rf db0-fork
git clone --depth 1 https://github.com/tavasti/db0.git db0-fork
cp -r db0-fork/packages/integrations/pi/src ~/.pi/agent/extensions/db0/
cd ~/.pi/agent/extensions/db0
# Create package.json with deps: @db0-ai/core, @db0-ai/backends-sqlite, typebox ^1.0.0
npm install
```

**Additional fixes**:

- Explicit `backend.persist()` call on startup ensures `db0.sqlite` is created immediately
- Proper Pi extension entry point (`index.ts` with default export function)
- `Type.String({ enum: [...] })` for scope parameter instead of unsupported `union`/`literal`

**Status**: Working on all computers. `db0_memory_list`, `db0_memory_write`, `db0_memory_search` tools functional.

## Decisions Made (2026-07-25 — isContextOverflow Local Fix)

### Pi updated to 0.82.0, local fix applied for `isContextOverflow` bug

**Issue**: Pi GitHub #7020 — "Sometimes Pi doesn't continue after compaction"
**Root cause**: `isContextOverflow` function doesn't detect overflow when model returns `stopReason="length"` with `output > 0`
**Symptom**: Pi compacts but sets `willRetry: false`, session stops progressing

### What was fixed

**Patch 1: `overflow.js`** — `isContextOverflow` Case 3

- **File**: `pi-coding-agent/node_modules/@earendil-works/pi-ai/dist/utils/overflow.js`
- **Before**: Required `message.usage.output === 0` AND `inputTokens >= contextWindow * 0.99`
- **After**: Removed `output === 0` requirement, lowered threshold to `contextWindow * 0.90`
- **Why**: When a model hits max output tokens, it may generate 1+ tokens before stopping. The `output === 0` check missed this. The 0.99 threshold was too close to the window edge.

**Patch 2: `agent-session.js`** — `_checkCompaction` threshold path

- **File**: `pi-coding-agent/dist/core/agent-session.js`
- **Before**: `shouldCompact` path always used `willRetry: false`
- **After**: When `stopReason === "length"`, sets `willRetry: true`
- **Why**: Even if overflow detection misses, the threshold path should retry when the model clearly wants to continue but ran out of output space.

### Backups

Original files backed up to: `backups/pre-overflow-fix-20260725-115657/`

- `overflow.js.bak` (9400 bytes)
- `agent-session.js.bak` (116116 bytes)

### Verification

Ran `test_pi.py` — 7/7 tests passed after patch. Pi starts, loads model, executes real tasks correctly.

### Why `reserveTokens: 25000` is a workaround, not a fix

Increasing `reserveTokens` moves the compaction threshold earlier, preventing the model from running out of output tokens. But if context grows past the threshold anyway (e.g. large tool results), the same problem recurs. The local fix addresses the root cause so Pi properly recovers from `stopReason: "length"` regardless of when it happens.

### Notes for future Pi updates

This fix must be re-applied after every `pi update` because it modifies files in `node_modules`. Track Pi GitHub #7020 for the upstream fix.

## Decisions Made (2026-07-12 — gentle-pi Spanish Patch Re-applied)

### gentle-pi patched after `pi update` + `gentle-pi` update

**Problem**: After `pi update` and gentle-pi package update, Pi was responding in Spanish (Rioplatense voseo) when the user writes in Spanish. The user wants responses in the same language as the input, without forced Spanish persona.

**What was patched** — 4 files in `~/.pi/agent/npm/node_modules/gentle-pi/`:

1. **`extensions/gentle-ai.ts`** — GENTLEMAN_PERSONA_PROMPT: removed "When the user writes Spanish, answer in natural Rioplatense Spanish with voseo." Replaced with "Always respond in the same language the user writes in." Same for NEUTRAL_PERSONA_PROMPT. `languageBoundary` ternary replaced with simple string.
2. **`assets/orchestrator.md`** — Removed "Spanish variant" reference, replaced Spanish comment examples with generic "Match the language of the thread or issue."
3. **`assets/orchestrator-delegation.md`** — Removed "even when the user speaks Spanish" phrase, replaced Spanish subagent instruction with generic non-English version.
4. **`skills/comment-writer/SKILL.md`** — Removed Spanish comment examples, replaced with "match the language of the issue or thread."

**Note**: All four files get overwritten on `pi update`. Re-apply after each update. Documented in `gentleman-install.md` section "Remove Spanish language responses."

## Decisions Pending

1. Any other packages in the current setup that need review?
2. Any other packages in the current setup that need review?

## Decisions Resolved

- `continue-packages-summary.md` removed — no longer relevant after migrating to `pi-goal-pro`.

## Decisions Made (2026-07-01)

### Chosen: `pi-goal-pro` replaces `pi-auto-continue`

**Rationale**: User input auto-suspend is the deciding feature. With pi-goal-hermes, typing a correction doesn't stop the auto-continue from firing again immediately after. With pi-goal-pro, typing any message suspends auto-continuation — if you see the agent doing something wrong, you can intervene and it won't kick the ball back.

**Also chosen for**: no-progress detection (safety net), token budgets, max turns, test suite + CI (more reliable package).

**What was dropped**: `@latent-variable/pi-auto-continue` — blindly sends "continue" with no intelligence about task completion.

### Loop-Police: Forked to fix tool-call loop false positives

Tool call loop detection had **no configurable threshold** — triggered on just 2 identical calls. This blocked legitimate repeated tool use (e.g. running a test script multiple times).

**Fix**: Added `TOOL_CALL_REPEAT_MIN` config key to fork `tavasti/pi-loop-police`.

- Default: 3 (up from implicit 2) — small safe improvement for all users
- Our config: 8 — allows same tool call 7 times before flagging

**Fork**: <https://github.com/tavasti/pi-loop-police>
**Install**: `pi install git:github.com/tavasti/pi-loop-police.git`

Actual config values applied:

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

Key changes from defaults: FILE_READ_LIMIT 4→30, SEARCH_EXPAND_LIMIT 3→8, STAGNATION_WINDOW 4→8, PARA_LOOP_THRESHOLD 3→30, CONSECUTIVE_LOOP_LIMIT 2→8, TOOL_CALL_REPEAT_MIN (new) = 8.

### Loop-Police Config Verified (2026-07-03)

Tested `TOOL_CALL_REPEAT_MIN: 8` with `bash test-loop.sh` using separate tool calls:

- **Different arguments** (`test-loop.sh 1`, `test-loop.sh 2`, ...): 11 identical-command calls with varying args — **no trigger** (treated as different commands)
- **Exact same command** (`bash test-loop.sh`): allowed 7 repetitions, **blocked on 8th call** with `⚠️ TOOL CALL LOOP` message
- Config works as expected — 7 identical tool calls allowed, 8th is blocked

### install.md Updated

- Added "Remove Old Packages" section with `pi uninstall npm:@latent-variable/pi-auto-continue`
- Replaced `pi-auto-continue` with `pi-goal-pro` in install commands
- Updated loop-police config with actual high values
- Added pi-goal-pro config section
- Replaced `/auto-continue-set` with `/goal` commands in "Start Autonomous Work"
- Added goal-related troubleshooting entries
- Updated summary sections

### Notes on Rejected Alternatives (kept for future reference)

**pi-goal-hermes**: Dropped because it lacks user-input auto-suspend. Would need a small code patch to add. Still viable if pi-goal-pro proves unreliable — the independent judge evaluation is its strength.

**pi-til-done**: Dropped — todo-based approach requires the agent to use todo tools naturally. No-config package (hardcoded limits) is less flexible.

**todo-enforcer**: Dropped — more complex config, works with existing todo.ts extension but overkill for our needs.

**pi-tasks**: Dropped — excellent for execution contracts but no auto-continuation built-in. Could complement pi-goal-pro later if evidence-gated completion becomes important.
