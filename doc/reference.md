# Reference

## Commands

### SDD (pi-sdd-kit)

| Command | Purpose |
| --- | --- |
| `/sdd-init` | Create or refresh openspec/config.yaml |
| `/sdd-new` | Start new SDD workflow |
| `/sdd-ff` | Fast-forward SDD |
| `/sdd-continue` | Continue existing SDD |

### Other

| Command | Purpose |
| --- | --- |
| `/todos` | View todos (rpiv-todo) |
| `/caps` | Toggle CAPS context files |
| `/handoff <text>` | Transfer context to new session |
| `/loop-police` | Check loop detection |
| `/loop-police set KEY=VAL` | Tune loop detection live |
| `/btw` | Side conversation channel (pi-btw) |

## Work Routing

| Request shape | Workflow |
| --- | --- |
| Small, clear, local edit | Inline direct work |
| Unknown codebase area or context-heavy investigation | Focused subagent delegation |
| Large, ambiguous, architectural, or high-review-risk change | SDD/OpenSpec flow via pi-sdd-kit |

## Memory

### pi-blackhole

Observational memory via background agents (observer/reflector/dropper). Memory is automatically captured during sessions — decisions, discoveries, and bug fixes are preserved across sessions through compaction summaries and the observations pool. This is in-session memory that survives compaction.

### MemoryWiki

Cross-session project-scoped memory via MCP. Tools appear as `mcp__memorywiki_memory__*`. Stores structured knowledge in `~/.agent_memory/project/` (per-project) and `~/.agent_memory/global/` (shared across projects). Complements blackhole: blackhole handles the current session's observations, MemoryWiki persists knowledge across sessions and machines.

### Comparison

| Aspect | pi-blackhole | MemoryWiki |
| --- | --- | --- |
| Scope | In-session, survives compaction | Cross-session, persistent |
| Trigger | Automatic (observer/reflector) | On-demand (tool calls) |
| Storage | Observations pool + compaction summary | SQLite + file index |
| Transport | Pi extension hook | MCP via stdio |

## Configuration

### Loop-Police (loop-police.json)

Key changes from defaults:

- FILE_READ_LIMIT: 4 → 30
- SEARCH_EXPAND_LIMIT: 3 → 8
- STAGNATION_WINDOW: 4 → 8
- PARA_LOOP_THRESHOLD: 3 → 30
- CONSECUTIVE_LOOP_LIMIT: 2 → 8
- TOOL_CALL_REPEAT_MIN (custom) = 8

### pi-blackhole (pi-blackhole-config.json)

Note: Pi's `reserveTokens` in `settings.json` controls compaction timing. Set blackhole's `compactAfterTokens` high (e.g. 999999) so Pi's native `reserveTokens` is the only trigger.

Key settings:

- `compactAfterTokens`: 999999 (Pi's reserveTokens is the only trigger)
- `memory`: true (enable observational memory)
- `observeAfterTokens`: 15000 (start observing after this many tokens)
- `reflectAfterTokens`: 25000 (start reflecting after this many tokens)
- `dropperPressureThreshold`: 0.70 (dropper activates at 70% pool capacity)
- `agentMaxTurns`: 16 (max turns for background agents)
- `observationsPoolMaxTokens`: 20000 (max observations pool size)

### Compaction (settings.json)

- `compaction.enabled`: true (Pi's native compaction must be enabled)
- `reserveTokens`: 15000 (compaction fires at contextWindow - reserveTokens)
- `keepRecentTokens`: 20000 (keep this many recent tokens)

How it works:

1. Pi's compaction triggers at its own threshold
2. Fires `session_before_compact`
3. Blackhole's hook intercepts
4. Produces structured vcc summary + OM injection
5. Returns as the compaction result

Blackhole is the engine, Pi's compaction is the trigger.

### HTTP Idle Timeout

`httpIdleTimeoutMs` in `settings.json` (milliseconds) is the maximum idle gap while waiting for HTTP headers or body chunks. It resets on every received chunk, so it is NOT a total-request cap.

Default: 300000 (5 min). Set to 600000 (10 min) for slow local models with long thinking phases. 0 disables it.
