# Pi Memory Solutions — Research Notes

> **Last updated:** 2026-08-18
> **Status:** Survey phase complete. 13 solutions researched, 6 deep-dived.

## Executive Summary

### Problem

Pi agents lack **cross-session memory**. Blackhole handles in-session memory (observations, reflections, compaction) but all state dies when the session ends. Users working on the same project across multiple sessions lose all context.

### User Constraints

- **6GB RAM VM** on a heavily-used 32GB desktop host — complex Docker stacks are risky
- **Multi-project workflow** — global memory causes context pollution between projects
- **Zero prompt injection** — memory fetched on-demand via tools, never pushed to context
- **User-editable** — must see and correct incorrect memories (no opaque vector databases)
- **Project-scoped** — organized by working directory, NOT by date

### Solutions Studied (16 total)

| Solution | Storage | User-editable | Project-scoped | Infra | Verdict |
| ---------- | --------- | --------------- | ---------------- | ------- | --------- |
| **MemoryWiki** | Markdown files | ✅ | ✅ | Minimal (Python) | **Best fit** |
| **Blackhole** | Session JSON | ✅ | ❌ (session-only) | None | In-session only |
| **pi-memory** | Markdown + qmd | ✅ | ❌ (global/daily) | None | Needs modification |
| **Agentkeep** | Obsidian vault | ✅ | ⚠️ (single vault) | Light (Node.js) | Good alternative |
| **Memora (pi-memora)** | ChromaDB vectors | ❌ | ✅ | Medium (Python+DB) | Not user-editable |
| **Hindsight** | PostgreSQL+pgvector | ❌ | ✅ (via tags) | Medium (PostgreSQL) | Not user-editable |
| **Cognee** | Neo4j+Postgres+Redis | ❌ | ⚠️ | Heavy (Docker stack) | Too heavy for 6GB VM |
| **Engram** | SQLite + FTS5 | ❌ | ✅ | Light (Go binary) | Agent doesn't save proactively |
| **pi-brain** | Markdown (.memory/) | ✅ | ✅ | None | Very new, no search |
| Metronix | SQLite+Redis+ES | ❌ | ❌ | Heavy (8GB, 4 services) | Too heavy |
| Mem0 | Cloud / archived OSS | ❌ | ❌ | Cloud or heavy | Cloud-only now |
| Zep | Managed / full stack | ❌ | ❌ | Heavy | Enterprise overkill |
| Graphiti | Neo4j/FalkorDB | ❌ | ❌ | Medium | Temporal graph only |
| Letta | SQLite+Chroma | ❌ | ❌ | Medium | Wrong architecture (agent platform) |
| LangMem | LangGraph only | ❌ | ❌ | N/A | No API, no MCP |
| Mnemoverse | SaaS only | ❌ | ❌ | Cloud | Lock-in risk |

### Top Recommendation: MemoryWiki

**MemoryWiki** is the only solution that meets all user constraints:

- **Project-scoped** — `.agent_memory/` per project directory
- **User-editable** — plain Markdown files you can read and fix
- **Zero injection** — agent fetches via MCP tools on-demand, nothing pushed to context
- **Minimal infra** — single Python process, MCP over stdio
- **Cognitive layering** — episodic (narratives), semantic (facts with confidence), procedural (workflows)
- **Provenance** — SHA256 source tracking, conflict history

**Setup:** `pip install memorywiki` + configure via `pi-mcp-extension`

### Alternative Stacks by Use Case

| Scenario | Recommended Stack |
| ---------- | ------------------- |
| Single Pi user, simplest possible | Blackhole + pi-memory (zero infra) |
| Multi-project, user control | **MemoryWiki** (best fit) |
| Want auto-extraction + retrieval | MemoryWiki + Memora via MCP |
| Want reasoning over memories | MemoryWiki + Hindsight via MCP |
| Need document ingestion + graph RAG | Cognee (requires larger VM) |

### What NOT to Use

- **Letta** — full agent platform, not a memory layer. Wrong architecture.
- **LangMem** — Python/LangGraph only. No API, no MCP. Requires custom bridge.
- **Zep (managed)** — enterprise overkill for a single user.
- **Mnemoverse** — SaaS-only. Lock-in risk.
- **Cognee (full stack)** — 3-4GB Docker compose not feasible on 6GB VM.
- **Hindsight (full image)** — 1.5-2GB Docker leaves no headroom on 6GB VM.
- **Engram** — agent doesn't save memories proactively (29 sessions, 1 memory saved in testing). Requires Go binary + background server.
- **pi-hippocampus** — requires Ollama 8B+ model (user's max is 4B). Falls back to regex-only without it.

### Architecture Overview

```
┌──────────────────────────────────────────────────────┐
│  Pi Agent                                            │
│                                                      │
│  ┌──────────┐  ┌───────────┐  ┌──────────────────┐  │
│  │ Blackhole │  │ pi-memory │  │ MemoryWiki (MCP) │  │
│  │ in-session│  │ cross-sess│  │ project-scoped   │  │
│  │ + compact │  │ + qmd     │  │ user-editable    │  │
│  │ native    │  │ native    │  │ markdown         │  │
│  └──────────┘  └───────────┘  └────────┬─────────┘  │
└────────────────────────────────────────┼─────────────┘
                                        │ MCP stdio
                              ┌─────────▼──────────┐
                              │ MemoryWiki Server   │
                              │ Python process      │
                              │ .agent_memory/ dirs │
                              └─────────────────────┘
```

### Key Decision Points

1. **Need cross-session memory?** No → Blackhole alone suffices.
2. **Need knowledge base?** (docs, tickets, specs) No → Cognee/Zep advantage disappears.
3. **Need multi-agent?** No → Metronix/Mem0 agent sharing unused.
4. **Infra budget?** Zero: pi-memory. Light: MemoryWiki/Memora. Medium: Graphiti/Hindsight. Heavy: Metronix/Zep.
5. **Auto-extraction vs agent-controlled?** Auto: Blackhole, Mem0, Memora, Hindsight. Agent: pi-memory, MemoryWiki.
6. **Temporal reasoning?** → Zep/Graphiti, Hindsight, Memora, Mnemoverse.
7. **Learn from mistakes?** → Mnemoverse (only one with outcome-based learning).
8. **Must be self-hosted?** → Eliminate Mnemoverse, Zep managed.
9. **Pi-native vs MCP?** Native: Blackhole, pi-memory, pi-memora. MCP: everything else.

---

## Current Setup: Blackhole

**Extension:** `pi-blackhole` (k0valik/pi-blackhole)
**Config:** `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`

### What it does

- **Algorithmic compaction** — deterministic, zero LLM cost. Replaces Pi's default LLM-based compaction with structured section extraction (goals, files, commits, preferences, transcript tail).
- **Observational memory** — 3 background LLM workers:
  - **Observer** — extracts timestamped facts from conversation (events, decisions, preferences)
  - **Reflector** — distills observations into durable reflections
  - **Dropper** — prunes low-value observations when pool exceeds token budget
- **Recall** — BM25 search over raw session JSONL, works post-compaction. Supports `#N` expand, `#N:path` drill-down, regex, file mode.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | **Single-session** — memory lives in session ledger, dies with session |
| Storage | Local JSON files in `~/.pi/agent/pi-blackhole/` |
| Context cost | Observations/reflections injected into compaction block (~2-5k tokens). Background workers make separate LLM calls. |
| Compaction cost | Zero (algorithmic, no LLM) |
| Cross-session | ❌ No |
| Multi-agent | ❌ No |
| Knowledge base | ❌ No (no document ingestion) |

### Config thresholds (default, medium ~128k context)

- `observeAfterTokens`: 15000
- `reflectAfterTokens`: 25000
- `compactAfterTokens`: 81000
- `observationsPoolMaxTokens`: 20000
- Worker models configurable with fallback chains and persisted cooldowns

### Modes

- **auto** (default) — workers run, auto-compaction fires at threshold
- **manual** — same workers, compaction only on `/blackhole`
- **off** — Pi handles compaction, memory off

---

## Metronix Memory

**Project:** mtrnix/metronix-memory (GitHub, Apache 2.0)
**Website:** <https://www.mtrnix.com/>
**Integration:** MCP via `pi-mcp-adapter`

### What it does

Self-hosted memory infrastructure for AI agents:

- **Hybrid RAG** — dense vectors (Qdrant) + sparse retrieval (SPLADE) + graph context (Neo4j)
- **Durable agent memory** — scoped per agent/workspace, lifecycle states (active, candidate, stale, archived)
- **Knowledge base ingestion** — Jira, Confluence, files, PDFs, Office docs
- **Conversation compaction** (opt-in) — session → durable memory extraction
- **RBAC + audit trails** — who wrote what, when, under what policy
- **Agent-to-agent context sharing** with provenance

### How memory storage works

| Mode | Who decides | How |
|------|-------------|-----|
| **Explicit (default)** | The **agent** (LLM) decides to call `memory_store` | Agent instructed via AGENTS.md/system prompt to store important facts. LLM makes the judgment call. |
| **Conversation Compaction (opt-in)** | The **system** extracts automatically | Raw events retained temporarily (7 days). At compaction triggers, LLM extracts facts/decisions/preferences. **Inferred records land as `candidate`** — don't affect behavior until reviewed/promoted. Explicit "remember this" from user go straight to `active`. |

### MCP Tools

- `metronix_search_fast` — vector search over knowledge base
- `metronix_store` — index documents into knowledge base
- `memory_store` / `memory_search` / `memory_delete` — agent memory CRUD
- `memory_batch_store` — bulk memory writes
- `memory_review_list` / `memory_review_resolve` — review candidate memories

### Context cost

- **Store:** ~one MCP tool call per memory (minimal)
- **Search:** ~500-2000 tokens of results per `memory_search` call (depends on `top_k`)
- **No background injection** — agent must explicitly call `memory_search` to retrieve. Zero cost when unused.
- **Compaction (opt-in):** separate LLM call, not from main context window

### Infrastructure requirements

- Docker stack: PostgreSQL + Qdrant + Neo4j + Redis
- **~8 GB RAM minimum** (6 GB absolute minimum)
- ~15 GB disk
- Runs 24/7 for cross-session memory to work

### Benchmarks (directional N=1)

- LoCoMo: 52.8% accuracy, 85.3% Recall@10
- LongMemEval-S: 59.0%
- MemoryAgentBench: 63.6%

---

## Pi Native Durable Memory

Built into Pi. Stores in `~/.pi/agent/durable-memory/`.

- JSON files, no external dependencies
- Agent can store/retrieve facts across sessions
- Simple keyword/text search (no vector, no graph)
- No RBAC, no audit, no knowledge base ingestion
- Zero infrastructure cost

---

## Mem0

**Project:** mem0ai/mem0 (GitHub, Apache 2.0)
**Website:** <https://www.mem0.ai/>
**Stars:** ~48K
**Pi integration:** Not native. Integratable via MCP or custom extension.

### What it does

Memory SDK that sits between your app and the LLM. Extracts facts from conversations, deduplicates, and serves via semantic + keyword + entity + temporal retrieval.

- **Fact extraction** — LLM distills messages into durable facts (not raw transcript). `infer=True` extracts, `infer=False` stores raw.
- **Multi-signal retrieval** — semantic (vector), keyword (BM25), entity linking, temporal scoring.
- **Deduplication** — hash-based, ADD-only lifecycle (v3). Memories accumulate rather than consolidate.
- **Scoping** — `user_id`, `agent_id`, `app_id`, `run_id` for multi-tenancy.
- **Memory layers** — conversation (in-flight), session (`run_id`), user (persistent).
- **Async processing** — `add()` returns immediately, processes in background.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, multi-user, multi-agent |
| Storage | SQL (facts) + Vector DB (embeddings) + Entity store. OSS: bring your own. Platform: managed. |
| Context cost | ~500-2000 tokens per `search()` call. Zero when not searched. |
| Extraction cost | One LLM call per `add()` (async). |
| Cross-session | ✅ |
| Multi-agent | ✅ (via `agent_id`) |
| Knowledge base | ❌ (conversations only) |
| Infrastructure | OSS: vector DB of choice (Chroma, Qdrant, etc.) + Postgres. Platform: fully managed. |

### Benchmarks

- LoCoMo: tested (results vary by config)
- LongMemEval: tested

---

## Zep

**Project:** getzep (commercial, with open-source Graphiti core)
**Website:** <https://www.getzep.com/>
**Paper:** arxiv.org/abs/2501.13956
**Stars:** Graphiti ~7K
**Pi integration:** Not native. Graphiti has MCP server.

### What it does

Enterprise memory platform built on **temporal knowledge graphs**. Facts have validity windows — tracks what's true now vs. what was true before.

- **Context Graph** — entities (nodes), facts/relationships (edges with temporal validity), episodes (provenance).
- **Fact invalidation** — when new data contradicts old, old fact gets an invalidation timestamp (not deleted).
- **Context Blocks** — token-efficient context assembly: user summary + relevant facts + dates.
- **Custom ontology** — define entity/edge types via Pydantic models, or let structure emerge.
- **Multi-source ingest** — chat, business data, documents, JSON.
- **Sub-200ms retrieval** — pre-configured, production-ready.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, multi-user, multi-agent, enterprise |
| Storage | Proprietary Context Graph Engine (Zep) or Neo4j/FalkorDB/Neptune (Graphiti OSS) |
| Context cost | Context Block injected per call. Token-efficient. |
| Extraction cost | LLM call per ingestion episode. |
| Cross-session | ✅ |
| Multi-agent | ✅ |
| Knowledge base | ✅ (docs, JSON, business data) |
| Infrastructure | Zep: managed cloud or self-hosted. Graphiti: self-hosted with graph DB. |

### Benchmarks

- LoCoMo: outperforms MemGPT (Letta) on Deep Memory Retrieval
- LongMemEval: strong on temporal reasoning, multi-hop

---

## Graphiti

**Project:** getzep/graphiti (GitHub, Apache 2.0)
**Website:** <https://github.com/getzep/graphiti>
**Stars:** ~7K
**Pi integration:** Has MCP server (`mcp_server/README.md`). Usable via `pi-mcp-extension`.

### What it does

Open-source temporal context graph engine — the core technology behind Zep. Same architecture as Zep but self-managed.

- **Temporal context graphs** — entities with evolving summaries, facts with validity windows, episodes for provenance.
- **Incremental construction** — no batch recomputation. New data integrates immediately.
- **Hybrid retrieval** — semantic + keyword (BM25) + graph traversal.
- **Graph backends** — Neo4j, FalkorDB, Kuzu, Neptune.
- **MCP server** — can expose graph tools to any MCP client (including Pi).

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, per-graph |
| Storage | Your choice: Neo4j, FalkorDB, Kuzu, Neptune |
| Context cost | Depends on query scope. No auto-injection. |
| Cross-session | ✅ |
| Multi-agent | Via separate graphs |
| Knowledge base | ✅ (documents, JSON, chat) |
| Infrastructure | Self-hosted. Requires graph DB + embedding model. |

---

## Hindsight

**Project:** vectorize-io/hindsight (GitHub, MIT)
**Website:** <https://hindsight.vectorize.io/>
**Stars:** ~4K
**Pi integration:** Not native. Has REST API — integratable via MCP or custom extension.

### What it does

Biomimetic memory system designed to make agents **learn, not just remember**. Organizes knowledge into a hierarchy with automatic consolidation.

- **Memory hierarchy** — Mental Models (user-curated) → Observations (auto-consolidated) → World Facts → Experience Facts.
- **Observation consolidation** — related facts merged into durable beliefs with evidence tracking and proof counts. Preserves history when updated.
- **TEMPR retrieval** — 4 parallel strategies: semantic, keyword (BM25), graph (entity connections), temporal.
- **Mission/Directives/Disposition** — configure the memory bank's identity, hard rules, and reasoning style.
- **`reflect()` operation** — LLM reasons over memories using mission/directives/disposition. Not just retrieval — reasoning.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, per memory bank |
| Storage | Postgres + Qdrant (managed) or self-hosted via Docker |
| Context cost | `recall()` returns relevant facts. `reflect()` returns reasoned output. |
| Extraction cost | LLM call per `retain()` for fact extraction + consolidation. |
| Cross-session | ✅ |
| Multi-agent | Via separate memory banks |
| Knowledge base | ✅ (documents API) |
| Infrastructure | Managed cloud or Docker self-hosted. |

### Benchmarks

- Claims state-of-the-art on long-term memory benchmarks
- Strong on temporal reasoning and multi-hop

---

## Letta (formerly MemGPT)

**Project:** letta-ai/letta (GitHub, Apache 2.0)
**Website:** <https://www.letta.com/>
**Stars:** ~24K
**Pi integration:** Not native. Designed as a standalone agent harness, not a memory layer for other agents.

### What it does

Platform for **stateful agents** with advanced memory. Originally MemGPT, rebranded to Letta. Focuses on agents that maintain identity and learn over time.

- **Memory blocks** — context window split into discrete functional units (identity, memory, messages). Systematic context management.
- **MemFS** — git-backed memory filesystem agents can inspect and edit. Shared across conversations.
- **Tiered memory** — core memory (in-context), archival memory (vector search), recall memory (chat history search).
- **Autonomous memory management** — agent decides what to store, update, or forget.
- **`/init` and `/doctor`** — bootstrap memory for a project, audit memory health.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, per agent |
| Storage | SQLite + Chroma (default), configurable |
| Context cost | Memory blocks injected into every turn. ~2-10k tokens depending on memory size. |
| Cross-session | ✅ |
| Multi-agent | Each agent has its own memory. No shared memory between agents. |
| Knowledge base | ❌ (agent interactions only) |
| Infrastructure | Self-hosted. Lightweight (SQLite + Chroma). |

### Note

Letta is primarily a **standalone agent framework**, not a memory layer you plug into another agent. Using it with Pi would require significant integration work.

---

## LangMem

**Project:** langchain-ai/langmem (GitHub, MIT)
**Website:** <https://langchain-ai.github.io/langmem/>
**Stars:** ~1K
**Pi integration:** Not applicable. Tied to LangGraph/LangChain ecosystem (Python).

### What it does

Lightweight Python SDK for long-term agent memory, part of LangChain's ecosystem.

- **Core primitives** — `create_manage_memory_tool()`, `create_search_memory_tool()` for LangGraph agents.
- **Memory types** — facts, preferences, behavioral patterns, prompt refinements.
- **LLM-driven extraction** — prompts the LLM to determine how to expand or consolidate memory state.
- **LangGraph integration** — works with LangGraph's `BaseStore` and checkpointer system.
- **Storage-agnostic** — functional primitives work with any storage; native LangGraph store integration.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, per user/agent |
| Storage | LangGraph BaseStore (Postgres, in-memory, etc.) |
| Context cost | Minimal. Agent calls memory tools on demand. |
| Cross-session | ✅ |
| Multi-agent | Via separate stores |
| Knowledge base | ❌ |
| Infrastructure | Depends on chosen store. |

### Note

LangMem is designed for **LangGraph agents** (Python). Not directly usable with Pi (TypeScript). Would require wrapping via MCP or HTTP.

---

## Cognee

**Project:** topoteretes/cognee (GitHub, Apache 2.0)
**Website:** <https://www.cognee.ai/>
**Stars:** ~2K
**Pi integration:** Not native. Has REST API — integratable via MCP.

### What it does

Open-source AI memory platform with graph-based knowledge representation. v1.0 released with Rust SDK, TypeScript SDK, and single Postgres option.

- **Graph memory** — documents → raw information → extracted concepts → relationships.
- **Multi-modal ingest** — PDFs, Office docs, markdown, text, Excel, PowerPoint.
- **Graph RAG** — queries traverse graph relationships, not just vector similarity.
- **Memory-native API** — `remember()`, `recall()`, `understand()` operations.
- **Single Postgres mode** — runs on just Postgres (no separate vector/graph DB needed).
- **SDKs** — Python, Rust, TypeScript.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, multi-user |
| Storage | Postgres (single DB mode) or Neo4j + vector DB |
| Context cost | Depends on query. No auto-injection. |
| Cross-session | ✅ |
| Multi-agent | Via separate memory spaces |
| Knowledge base | ✅ (extensive document support) |
| Infrastructure | Self-hosted (Postgres minimum) or Cognee Cloud. |

---

## Microsoft Memora

**Project:** microsoft/Memora (GitHub, MIT)
**Paper:** arxiv.org/abs/2602.03315
**Pi integration:** ✅ via `pi-memora` npm package + MCP server.
**Stars:** ~1K

### What it does

Microsoft Research memory system with a **harmonic memory representation** that separates what is stored from how it's organized.

- **Three-layer memory entry**:
  - **Memory value** (not indexed) — full stored information, preserving fine-grained details.
  - **Primary abstraction** (indexed) — one-to-one summary, canonical unit for updates.
  - **Cue anchors** (indexed) — multiple semantic entry points for many-to-many connections.
- **Retrieval strategies** — semantic, prompted (LLM-guided multi-step), hybrid (semantic + BM25), GRPO (RL-based, experimental).
- **Memory types** — factual, episodic, procedural.
- **Shared memory space** — unified memory across agents in same environment.
- **Storage backends** — ChromaDB, Redis.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, multi-agent |
| Storage | ChromaDB (default) or Redis |
| Context cost | ~500-2000 tokens per `query()` call. |
| Extraction cost | LLM call per `add()` for abstraction + cue generation. |
| Cross-session | ✅ |
| Multi-agent | ✅ (shared memory space) |
| Knowledge base | ✅ (documents, conversations) |
| Infrastructure | Self-hosted. Python + ChromaDB. `pi-memora` wraps it as MCP. |

### Pi Integration (`pi-memora`)

- Install: `pi install npm:pi-memora`
- Exposes Memora as an MCP server via `pi-mcp-extension`
- Automatic recall and capture hooks for Pi
- Works with Codex too

### Benchmarks

- LoCoMo: tested with multiple configs
- LongMemEval: tested
- ICML 2026 paper

---

## Mnemoverse

**Project:** Mnemoverse (commercial SaaS, research-backed)
**Website:** <https://mnemoverse.com/>
**Pi integration:** Not native. REST API — integratable via MCP.

### What it does

Persistent memory API with **Hebbian learning** and **hyperbolic space** representation. Designed to learn from outcomes, not just retrieve.

- **Hebbian associations** — three-factor learning (Rescorla-Wagner style). Memories update valence based on outcomes.
- **Prediction-error feedback** — if a memory leads to a wrong answer, its weight decreases. Learning from mistakes.
- **Memory consolidation** — HDBSCAN clustering + Von Restorff effect (distinct items remembered better).
- **Hyperbolic embeddings** — Poincaré ball for tree-structured hierarchies with O(log n) distortion.
- **Semantic Level of Detail (SLoD)** — continuous "zoom" from individual facts to global themes.
- **Cross-tool memory** — one API key works across Claude, ChatGPT, Cursor, VS Code, Python.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, cross-tool |
| Storage | Managed (SaaS only) |
| Context cost | Minimal per recall call. |
| Cross-session | ✅ |
| Multi-agent | Via separate memory spaces |
| Knowledge base | ❌ (interaction memory only) |
| Infrastructure | Fully managed SaaS. No self-host option. |

### Note

Mnemoverse is the most research-driven (biomimetic learning) but also the most locked-in (SaaS only, no self-host). Unique learning-from-outcomes capability.

---

## pi-memory

**Project:** jayzeng/pi-memory (GitHub)
**Website:** <https://www.npmjs.com/package/pi-memory>
**Pi integration:** ✅ Native Pi extension.
**Install:** `pi install npm:pi-memory`

### What it does

Pi-specific memory extension using **qmd** (full-text + vector search) over markdown files. Files are the index.

- **Three memory layers**:
  - **Daily logs** — running journal of session activity.
  - **Long-term memory** — durable facts and decisions (`MEMORY.md`).
  - **Scratchpad** — temporary working notes.
- **qmd-powered search** — semantic + keyword search over markdown files. No separate metadata store.
- **Files as index** — memory lives in `~/.pi/agent/memory/` as markdown. `git diff` shows changes. `cat` reads memory.
- **Automatic embeddings** — incremental `qmd embed` runs in background after updates.
- **No extraction pipeline** — what the agent writes is what's stored. No sync drift.

### Key characteristics

| Aspect | Detail |
| -------- | -------- |
| Scope | Cross-session, single agent |
| Storage | Markdown files in `~/.pi/agent/memory/` + qmd index |
| Context cost | `memory_search` returns relevant snippets. No auto-injection of full memory. |
| Extraction cost | None — agent writes directly. No LLM extraction step. |
| Cross-session | ✅ |
| Multi-agent | ❌ |
| Knowledge base | ❌ |
| Infrastructure | None beyond qmd (local binary). |

### Note

pi-memory is the **most popular Pi memory extension** listed in the official Pi package directory. Simplest to adopt for Pi-specific cross-session memory.

---

## pi-memory Modification Study

**Status:** Studied, not implemented. Documenting findings for future reference.

### Problems Identified (from prior use, July 2025)

1. **Context injection pollution** — `before_agent_start` hook injects ~16K chars into every turn:
   - SCRATCHPAD.md (~2K)
   - Today's daily log (~3K)
   - MEMORY.md (~4K)
   - Yesterday's daily log (~3K)
   - Handoff notes (~4K)

2. **Daily logs are the wrong axis** — memories organized by date, not by project:
   - Same project worked Mon, Wed, next Tue → memory scattered across 3+ daily files
   - Projects A, B, C worked same day → all mixed in one daily file
   - User's pattern: multi-project per day, same project across weeks

3. **Global storage** — `~/.pi/agent/memory/` is shared across all projects:
   - Working on project X gets flooded with memories from projects Y and Z
   - No project scoping mechanism

4. **No search scoping** — `memory_search` returns results from all projects, not just current working directory

### What Works

- **Tools are on-demand** — `memory_search`, `memory_write`, `memory_read` don't inject context
- **qmd search** — semantic + keyword search over markdown is solid
- **File-based** — git-tracked, human-readable, no sync drift
- **Zero infra** — just qmd binary

### Modification Approach

Two options to make pi-memory usable for multi-project work:

**Option A: Fork pi-memory**

- Kill `before_agent_start` injection (add `PI_MEMORY_NO_INJECT=1` env var, ~5 lines)
- Change storage from `~/.pi/agent/memory/` to `./.pi/memory/` (per-project, git-tracked)
- Drop daily logs entirely — replace with `MEMORY.md` + `decisions/` + `lessons/`
- Keep tools as-is (they work against the storage dir)

**Option B: Build minimal extension from scratch**

- ~200 lines TypeScript
- 3 tools: `mem_write` (append to `./.pi/memory/MEMORY.md`), `mem_read`, `mem_search` (qmd)
- No injection, no daily logs, no scratchpad, no handoff
- Project-local by design (`./.pi/memory/`)

### Why the daily log model fails for this user

The user's work pattern:

```
Monday:    Project A (morning) → Project B (afternoon) → Project C (evening)
Wednesday: Project A (continuation)
Next week: Project B (new feature)
```

pi-memory's daily model:

- `daily/2025-07-14.md` contains A+B+C mixed together
- Searching "auth decision" for Project A returns results from Project B that happened same day
- Project A's context split across `daily/2025-07-14.md`, `daily/2025-07-16.md`, `daily/2025-07-21.md`

Required model:

- `./.pi/memory/MEMORY.md` inside each project directory
- Search returns only that project's memories
- No date-based splitting — all project A memories in one place

---

## Additional Solutions from Earlier Research

**Status:** Discovered in pi-setup session logs (July 2026) and Reddit r/PiCodingAgent discussions. These were considered but not deeply evaluated. Documented here for completeness.

### Engram (Gentleman-Programming/engram)

**Stars:** ~5K | **Language:** Go | **Storage:** SQLite + FTS5
**Pi integration:** `pi-engram` (npm), `gentle-engram` (gentle-pi), `engram setup pi`

Most popular memory project in the Pi ecosystem. Agent-agnostic — works with any MCP-capable agent.

**Architecture:**

- **Single Go binary** with SQLite + FTS5 full-text search
- Exposed via CLI, HTTP API, MCP server (stdio), and interactive TUI
- 20 MCP tools: `mem_save`, `mem_search`, `mem_context`, `mem_timeline`, `mem_session_summary`, etc.
- **Three capture mechanisms:**
  1. Agent calls `mem_save` explicitly (primary path)
  2. Session end summary via `mem_session_summary`
  3. Passive capture via `mem_capture_passive`
- **Progressive disclosure** — 3-layer pattern: search → timeline → full observation
- **Memory hygiene** — exact dedupe, topic upserts, lifecycle review
- **Engram Cloud** — optional cloud sync for cross-device

**Why rejected (from session logs):**

1. **Initial rejection (July 3):** "requires Go binary, heavier setup" — user chose db0 instead
2. **Severe underutilization:** Engram server had **29 recorded sessions but only 1 memory saved** (a reserveTokens config change). Agent rarely called `mem_save` without explicit prompting.
3. **Final removal (July 26):** gentle-engram dropped during de-gentle-pi because "needs gentle-pi orchestrator prompting to actually save observations"
4. **Pi extension (`pi-engram`):** Thin adapter that connects Pi session events to `engram serve` HTTP server. Requires separate Go binary running in background.

**Verdict:** Good architecture, but **agent doesn't save memories proactively** without heavy prompting. Requires Go binary + background server. Underutilized in practice.

### pi-hippocampus (lebonbruce/pi-hippocampus)

**Stars:** ~8 | **Language:** TypeScript | **Storage:** SQLite (better-sqlite3 + sqlite-vec)
**Pi integration:** Native extension (git clone + npm install)

Biomimetic memory extension with hippocampus architecture.

**Architecture:**

- **Memory types:** Facts, Rules, Events
- **Forgetting curve:** Unimportant stuff fades over time
- **Long-term potentiation (LTP):** Frequently recalled memories gain weight
- **Associative recall:** Searches spread along connection links
- **Sleep consolidation:** Merges similar fragments on session close (zero LLM cost)
- **Cross-project "intuition":** Semantic similarity across projects

**Requirements:**

- **Ollama + 8B+ local model** strongly recommended for core features (Muscle Memory, Holographic Search)
- Falls back to regex mode without local LLM (significantly reduced functionality)
- Dependencies: better-sqlite3, sqlite-vec, @xenova/transformers (local HuggingFace model)

**Why rejected:** User's max model is Qwen3.5-4B on hermo — insufficient for the 8B+ requirement. Without local LLM, functionality is severely limited to keyword matching.

### pi-honcho-memory (npm:pi-honcho)

**Stars:** ~17 | **Storage:** Honcho cloud service
**Pi integration:** Native npm extension

Service-based memory approach backed by Honcho.

**Why not considered further:** Requires cloud service dependency. User wants self-hosted/local solution.

### pi-mempalace (Jabbslad/pi-mempalace)

**Stars:** ~0 (fork) | **Language:** TypeScript | **Storage:** SQLite + sqlite-vec
**Pi integration:** Native npm extension

Persistent memory with verbatim storage + semantic search.

**Architecture:**

- **4-layer memory stack:** Identity (L0), Essential Story (L1), Project Context (L2), Deep Semantic Search (L3)
- **Raw verbatim storage** of conversation exchanges
- Auto-capture on session shutdown/compaction
- Dependencies: better-sqlite3, sqlite-vec, @huggingface/transformers (all-MiniLM-L6-v2)

**Why not considered further:** Heavy local dependencies. SQLite storage not user-editable. No project scoping.

### pi-agent-memory (HaqimIskandar)

**Stars:** ~0 | **Storage:** ChromaDB + FTS5
**Pi integration:** Native npm extension

Fork/adaptation of claude-mem (55K+ stars). Cross-session, cross-engine memory with hybrid search.

**Why not considered further:** ChromaDB storage (not user-editable). Low maturity. Heavy dependencies.

### pi-brain (Whamp/pi-brain)

**Stars:** ~0 | **Language:** TypeScript | **Storage:** `.memory/` directory (Markdown)
**Pi integration:** Native npm extension, zero dependencies

Versioned memory — agents commit decisions to a `.memory/` directory with git-like branching.

**Architecture:**

- **Git-like memory:** commit, branch, merge operations
- Skills-based: `/skill:brain` initializes, agent decides when to commit
- Markdown files in `.memory/` — user-editable
- Tools: `memory_commit`, `memory_branch`, `memory_recall`, `memory_status`

**Why interesting:** User-editable markdown, project-scoped (`.memory/` in project), zero dependencies.

**Limitations:** No semantic search, no provenance tracking, very new (low maturity).

### pi-mem (jo-inc/pi-mem)

**Stars:** ~0 | **Language:** TypeScript | **Storage:** Markdown files
**Pi integration:** Native extension + MCP

Plain-Markdown persistent memory inspired by OpenClaw's approach.

**Why not considered further:** Similar to pi-memory but less mature. Global storage (not project-scoped).

### pi-hermes-memory (npm:pi-hermes-memory)

**Stars:** ~0 | **Storage:** SQLite + FTS5
**Pi integration:** Native npm extension

Port of Hermes agent memory system. Token-aware policy-only memory, auto-consolidation, procedural skills, 732 tests.

**Why not considered further:** SQLite storage (not user-editable). Low maturity.

### hindsight-pi (walodayeet)

**Stars:** ~19 | **Storage:** Hindsight server (self-hosted)
**Pi integration:** `npm:@walodayeet/hindsight-pi`

Most transparent Pi-Hindsight integration. Wrapper for self-hosted Hindsight server.

**Why not considered further:** Hindsight already covered in deep-dive. This is just the Pi wrapper.

### pi-memory-system (Hdaisen/pi-memory-system)

**Stars:** ~0 | **Storage:** Markdown (3-layer)
**Pi integration:** Native extension

Three-layer Markdown memory system: Core Memory, Working Memory, Long-term Memory.

**Why not considered further:** Very new, low maturity. No semantic search. Global storage.

### pi-memory-stone (npm:pi-memory-stone)

**Stars:** ~0 | **Storage:** SQLite + FTS5
**Pi integration:** Native npm extension

Global memory extension with session search. Raw Pi session JSONL as source of truth, builds searchable SQLite + FTS5 index.

**Why not considered further:** SQLite storage (not user-editable). Global scope. Low maturity.

---

## Hierarchical Wiki Memory Solutions

**Status:** Studied August 2026. User requested investigation of memory solutions that store data as hierarchical, user-editable wikis — so incorrect memories can be seen and fixed directly.

### Motivation

Most agent memory systems store data in vector indices or databases that are opaque to the user. When the agent stores wrong facts, stale preferences, or hallucinated decisions, there's no clear way to find and fix them. The wiki approach solves this by keeping memory as plain Markdown files organized hierarchically — grep-able, diff-able, git-trackable, and directly editable.

### Solutions Compared

#### 1. MemoryWiki — Best Overall Fit

**Project:** MemoryWiki/MemoryWiki (GitHub, Apache 2.0)
**Status:** v0.1.1 candidate
**Infra:** Python process + optional MCP server

**What it does:**

Local-first, Markdown-native memory with cognitive layering. Stores memory as Markdown/JSONL in project-local `.agent_memory/` directories.

- **Cognitive layering** — episodic narratives, semantic facts (with `confidence`, `strength`, `source_refs`, `update_log`), and procedural workflows tracked separately.
- **Project-scoped by design** — `.agent_memory/project` lives inside each project. No global mixing.
- **Provenance-aware** — SHA256-backed source references.
- **Conflict-friendly** — new evidence appends to update history, doesn't silently overwrite.
- **Read-first MCP** — server is read-only by default. Writes require explicit env var gates.
- **Write-gated** — save, ingest, forget all require explicit opt-in.
- **Bilingual prompt-injection defense** — English and Chinese instruction-shaped memory neutralized before recall.

**Memory layout per project:**

```
your-project/.agent_memory/project/
  MEMORY.md                         # hot project notes
  USER.md                           # optional local user preferences
  PROJECT_PROFILE.md                # compact project map
  INDEX.md                          # generated readable index
  episodes/YYYY-MM-DD.md            # daily narrative layer
  sessions/session-YYYYMMDD-HHMMSS.md
  semantic/*.md                     # stable facts and concepts
  procedures/*.md                   # reusable workflows
  sources/*                         # read-only source evidence
  retrieval/index.jsonl             # rebuildable retrieval sidecar
  audit.jsonl                       # forget/review audit trail
```

**User assessment:**

| Criterion | Verdict |
| --- | --- |
| Project-scoped | ✅ Native — `.agent_memory/project` per project |
| Zero injection | ✅ Read-first MCP, write-gated, no `before_agent_start` |
| Minimal infra | ✅ Python process, starts on demand via MCP stdio |
| User editable | ✅ Plain markdown, grep/diff/edit directly |
| Pi compatible | ✅ Via `pi-mcp-extension` (stdio MCP) |
| Cross-session | ✅ Files persist across sessions |
| Search quality | ✅ Hybrid: semantic (embeddings) + keyword (BM25) + graph |

**Downsides:**

- Early software (v0.1.1 candidate). Extracted from a working local system but not battle-tested at scale.
- Requires Python + pip install.
- MCP server is optional — CLI-only mode available but less convenient for Pi.

#### 2. Agentkeep — Best Human UI

**Project:** victorv2i/agentkeep (GitHub, MIT)
**Status:** Production-ready
**Infra:** Node.js + pnpm + Next.js web app + MCP server

**What it does:**

Obsidian-compatible Markdown vault with a polished web UI for browsing and editing agent memory. Designed as "your agent's memory, as a vault you can read."

- **Web UI** — note list, raw markdown editor, live `[[wikilinks]]`, backlinks, autosave, provenance, undo for agent edits.
- **Graph view** — force-directed graph of all notes and links, with memory notes highlighted.
- **Capture inbox** — quick thoughts land in `inbox/`, agent files them into memory later.
- **Safe two-driver editing** — CAS, atomic writes, git commits. Agent and human edits don't clobber each other.
- **Deliberately no recall engine** — no embeddings, no recall ranking, no model or API key. The connected agent does the reasoning.
- **Obsidian-compatible** — works with existing Obsidian vaults.
- **9 MCP tools** — `search`, `read_note`, `write_note`, `list_notes`, `list_tasks`, `get_backlinks`, `capture`, `remember`, `delete_note`.

**User assessment:**

| Criterion | Verdict |
| --- | --- |
| Project-scoped | ⚠️ Single vault, not per-project. Projects are note categories. |
| Zero injection | ✅ Deliberately no recall engine |
| Minimal infra | ⚠️ Node.js + pnpm + Next.js web app + MCP server |
| User editable | ✅ Web UI with editor, graph, backlinks, undo |
| Pi compatible | ✅ Via `pi-mcp-extension` (stdio MCP) |
| Cross-session | ✅ Files persist across sessions |
| Search quality | ⚠️ Keyword search only, no vector/embeddings |

**Downsides:**

- Single vault model — doesn't solve the multi-project isolation problem natively. You'd need separate vaults per project and switch between them.
- Heavier infra: requires Node.js, pnpm, and a web server process.
- No vector search — relies on the agent to do semantic reasoning over keyword search results.
- No auto-extraction — agent must explicitly call `remember`.

#### 3. mwe-mcp (Memory Wiki Engine) — Overkill for Single User

**Project:** Fr4nZ82/mwe-mcp (GitHub, AGPL 3.0)
**Status:** v1.5
**Infra:** Single Rust binary (self-contained, bundled embedder + SQLite)

**What it does:**

Multi-agent shared Markdown wiki with per-fragment ACL, temporal validity, and provenance. Designed for families/teams sharing memory across multiple agents and devices.

- **Per-fragment ACL** — each fact on a page has independent visibility rules. Same page, two readers, two answers.
- **Temporal validity** — facts carry validity windows, close on contradiction/expiry/completion.
- **Nightly REM cycle** — dedup, merge near-synonym pages, close open items, re-anchor dates, recompile prose.
- **Owner vs sender separation** — who a fact is about and who reported it stay separate.
- **Built-in dashboard** — PWA for memory exploration, correction, admin.
- **10 MCP tool families** — conversation, events, approval, read, audit, setup, dashboard, smart-wiki, skills, bootstrap.

**User assessment:**

| Criterion | Verdict |
| --- | --- |
| Project-scoped | ❌ Designed for multi-user families/teams sharing one wiki |
| Zero injection | ✅ Per-turn recall window |
| Minimal infra | ❌ Needs 24/7 server, nightly REM cycle, internal LLM |
| User editable | ✅ Dashboard with per-fact corrections |
| Pi compatible | ⚠️ HTTP transport only (not stdio) |
| Cross-session | ✅ Persistent wiki |
| Search quality | ✅ Local embeddings + navigator (walks wiki like a person) |

**Downsides:**

- Designed for "family sharing memory across devices" — wrong problem for a single developer.
- Requires a dedicated always-on server with an internal LLM (Ollama or API).
- AGPL license with commercial option — restrictive for some use cases.
- On an unstable 6GB VM, a 24/7 Rust service + Ollama is risky.
- HTTP-only MCP transport (not stdio) — requires `pi-mcp-adapter` with HTTP support.

#### 4. wiki-memory — Too Limited

**Project:** vladyslavpecherytsia/wiki-memory (GitHub, MIT)
**Status:** Minimal Python library
**Infra:** None (files only)

**What it does:**

Lightweight file-based knowledge management with a 2-phase commit: agent proposes changes, user must explicitly approve before writing.

- **2-phase commit** — `prepare_update()` generates preview + token, `confirm_update()` writes after approval.
- **Token safety** — expires after 10 minutes, single-use, can't be replayed.
- **5 tools** — `list_wiki_pages`, `read_wiki_page`, `search_wiki`, `prepare_wiki_update`, `confirm_wiki_update`.

**Downsides:**

- **No MCP** — only LangChain/LangGraph integration (Python). Cannot integrate with Pi.
- Keyword search only, no vector search.
- Requires explicit human approval for every write — impractical for routine memory.

#### 5. llm-wiki-agent — Wrong Category

**Project:** SamurAIGPT/llm-wiki-agent (GitHub, MIT)
**Status:** Claude Code skill
**Infra:** Python scripts

**What it does:**

Auto-builds a wiki from ingested documents. Creates entity pages, concept pages, knowledge graphs, and a living overview.

**Downsides:**

- **Knowledge base builder, not agent memory.** Designed for ingesting papers, books, and documents into a reference wiki.
- No MCP, no Pi integration.
- No cross-session memory for the agent itself.

### Wiki Solutions Comparison

| Feature | MemoryWiki | Agentkeep | mwe-mcp | wiki-memory | llm-wiki-agent |
| --- | --- | --- | --- | --- | --- |
| Project-scoped | ✅ native | ⚠️ single vault | ❌ global wiki | ✅ dir-based | N/A |
| Zero injection | ✅ | ✅ | ✅ | ✅ | N/A |
| Vector search | ✅ | ❌ | ✅ | ❌ | ❌ |
| User web UI | ❌ CLI only | ✅ polished | ✅ dashboard | ❌ | ❌ |
| Git-friendly | ✅ | ✅ | ✅ | ✅ | ✅ |
| Provenance | ✅ | ✅ | ✅ (per-fragment) | ⚠️ basic | ✅ |
| Temporal validity | ❌ | ❌ | ✅ | ❌ | ❌ |
| ACL / multi-user | ❌ | ❌ | ✅ | ❌ | ❌ |
| MCP support | ✅ stdio | ✅ stdio | ✅ HTTP only | ❌ | ❌ |
| Pi compatible | ✅ | ✅ | ⚠️ | ❌ | ❌ |
| Infra | Python (light) | Node.js (medium) | Rust 24/7 (heavy) | None | Scripts |
| Auto-extraction | ✅ (gated) | ❌ | ✅ (nightly REM) | ❌ | N/A |
| License | Apache 2.0 | MIT | AGPL 3.0 | MIT | MIT |

### Recommendation

**For this user's constraints** (multi-project, zero injection, minimal infra, user-editable, Pi-compatible):

1. **MemoryWiki** — clear winner. Native project scoping, lightweight Python MCP, editable markdown, cognitive layering with provenance.
2. **Agentkeep** — second choice if the web UI for browsing/editing memory is worth the extra infra (Node.js + web app). Single vault is a limitation for multi-project work.
3. **mwe-mcp** — eliminate. Designed for multi-user families, requires 24/7 server + internal LLM. Overkill and wrong problem.
4. **wiki-memory** — eliminate. No MCP, LangChain-only.
5. **llm-wiki-agent** — eliminate. Wrong category (knowledge base, not agent memory).

### How MemoryWiki Fits the Overall Picture

MemoryWiki fills the gap that pi-memory's modification study identified: **project-scoped, user-editable, zero-injection cross-session memory**. Compared to the modified pi-memory approach:

| Aspect | Modified pi-memory | MemoryWiki |
| --- | --- | --- |
| Project scope | `./.pi/memory/` (manual convention) | `.agent_memory/project` (native) |
| Search | qmd (vector + keyword) | Hybrid (embeddings + BM25 + graph) |
| Cognitive layering | Flat MEMORY.md | Episodic / semantic / procedural |
| Provenance | None | SHA256 source refs + update log |
| Auto-extraction | None | Gated (write-gated) |
| Infra | qmd binary | Python + MCP server |
| Pi integration | Native extension (if forked) | MCP via `pi-mcp-extension` |
| Maturity | Unproven fork | v0.1.1, extracted from working system |

MemoryWiki trades the simplicity of a single markdown file for structured cognitive layering and provenance — at the cost of requiring an MCP server process instead of a native extension.

---

## MemoryWiki Stack Combinations

**Status:** Decision August 2026. Selected Stack 2 (MemoryWiki + Blackhole) as starting point.

MemoryWiki is the foundation — every stack below includes it. The variation is what you layer on top to address specific gaps.

### MemoryWiki MCP Tools (what the agent gets)

| Tool | Read/Write | Purpose |
| --- | --- | --- |
| `memorywiki_recall` | Read | Hybrid search (semantic + BM25 + graph) over project/global memory |
| `memorywiki_context` | Read | Assemble a context capsule (profile + metadata) for session startup |
| `memorywiki_list` | Read | List memories by scope/kind/concept (inventory without full bodies) |
| `memorywiki_read_memory` | Read | Read one memory item or hot file |
| `memorywiki_index_maintain` | Read (dry-run) / Write (gated) | Rebuild retrieval index sidecars |
| `memorywiki_write_session` | Write (gated) | Save a session summary into memory |
| `memorywiki_crystallize` | Write (gated) | Crystallize an approved answer into semantic/procedural memory |
| `memorywiki_ingest_source` | Write (gated) | Ingest a source document with SHA256 provenance |
| `memorywiki_forget` | Write (gated, dry-run-first) | Audited memory deletion |

All write tools are **gated** — they require `MEMORY_MCP_WRITE_ENABLED=true`. By default the MCP server is **read-only**.

### MemoryWiki File Layout (per project)

```
your-project/.agent_memory/project/
  MEMORY.md                         # hot project notes
  USER.md                           # optional local user preferences
  PROJECT_PROFILE.md                # compact project map
  INDEX.md                          # generated readable index
  episodes/YYYY-MM-DD.md            # daily narrative layer
  sessions/session-YYYYMMDD-HHMMSS.md
  semantic/*.md                     # stable facts and concepts
  procedures/*.md                   # reusable workflows
  sources/*                         # read-only source evidence
  retrieval/index.jsonl             # rebuildable retrieval sidecar
  audit.jsonl                       # forget/review audit trail
```

### Stack 1: MemoryWiki Alone (Baseline)

**What it gives you:** Project-scoped cross-session memory with zero injection.

**How it works:**

- Pi connects to MemoryWiki via `pi-mcp-extension` (stdio transport)
- The agent calls `memorywiki_recall` or `memorywiki_context` when it needs prior context
- At session end, the agent calls `memorywiki_write_session` to save a summary
- All memory lives in `.agent_memory/project/` inside each project directory

**Setup:**

```bash
pip install -e "git+https://github.com/MemoryWiki/MemoryWiki.git#[mcp]"
# Then configure pi-mcp-extension with stdio transport pointing to memorywiki-mcp
```

**Pros:** Minimal infra (one Python process). Fully user-editable. Project-isolated.
**Cons:** No auto-extraction — the agent must be prompted to save. No in-session memory (observations/reflections). No compaction.

### Stack 2: MemoryWiki + Blackhole (Recommended Default)

**What it adds:** In-session memory (observations/reflections) + free algorithmic compaction.

**How they complement each other:**

| Layer | Blackhole (in-session) | MemoryWiki (cross-session) |
| --- | --- | --- |
| **Scope** | Lives only while session runs | Persists across sessions |
| **Storage** | `~/.pi/agent/pi-blackhole/` (JSON) | `.agent_memory/` (Markdown) |
| **Role** | Observations, reflections, compaction | Durable facts, decisions, workflows |
| **Lifecycle** | Dies with session | Survives forever |

**Flow:**

1. During session: Blackhole observer/reflector capture facts in real-time
2. At compaction: Blackhole's algorithmic compaction keeps the context window lean
3. At session end: Agent calls `memorywiki_write_session` to save a summary to the project's `.agent_memory/`
4. Next session: Agent calls `memorywiki_context` or `memorywiki_recall` to load prior project context

**Why this combo:** Blackhole is already installed and handles the "within-session" problem for free. MemoryWiki handles the "between-session" problem. They don't conflict — different scopes, different storage. No opaque databases — everything is grep-able Markdown.

### Stack 3: MemoryWiki + Blackhole + Memora (Auto-Extraction)

**What it adds:** Automatic fact extraction from conversations + cue-based retrieval.

**How it works:**

- Memora (`pi-memora`) runs as a separate MCP server alongside MemoryWiki
- Memora's `memora_remember` auto-extracts facts from conversation (harmonic memory: value + abstraction + cue anchors)
- Memora stores in ChromaDB (vectors) — **not user-editable**, but great for retrieval
- MemoryWiki remains the **source of truth** for user-editable memory

**Complementary roles:**

- **Memora** = fast auto-extraction + semantic search (the agent doesn't need to remember to save)
- **MemoryWiki** = curated, structured, user-editable memory (the agent periodically crystallizes Memora findings into MemoryWiki)

**Setup cost:** Adds ChromaDB + Python process. On 6GB VM, use slim mode with external embeddings (don't run local embedding models).

**Risk:** Adds a non-user-editable layer. Memora's ChromaDB is opaque — you can't `grep` it. Only use if auto-extraction is worth the trade-off.

### Stack 4: MemoryWiki + Blackhole + Hindsight (Reasoning Over Memory)

**What it adds:** The `reflect()` operation — LLM reasons over memories with mission/directives/disposition, not just retrieval.

**How it works:**

- Hindsight runs as a separate MCP server (HTTP transport, needs `pi-mcp-adapter`)
- Agent stores memories via `retain()`, retrieves via `recall()`, and **reasons** via `reflect()`
- Hindsight does observation consolidation — related facts auto-merge into durable beliefs

**Complementary roles:**

- **MemoryWiki** = structured, editable project memory (what happened, what we decided)
- **Hindsight** = reasoning layer (what does it mean, what should we learn, what patterns emerge)

**Setup cost:** Docker container (slim image ~512MB-1GB) or Python + embedded PostgreSQL. Tight on 6GB VM.

**Risk:** Heaviest of the practical options. HTTP transport (not stdio) means an extra adapter. PostgreSQL is not user-editable.

### Stack Comparison

| | Stack 1: MW only | Stack 2: MW + BH | Stack 3: MW + BH + Memora | Stack 4: MW + BH + Hindsight |
| --- | --- | --- | --- | --- |
| **In-session memory** | ❌ | ✅ (observations/reflections) | ✅ | ✅ |
| **Cross-session memory** | ✅ | ✅ | ✅ | ✅ |
| **Compaction** | ❌ (Pi default, LLM cost) | ✅ (free, algorithmic) | ✅ | ✅ |
| **Auto-extraction** | ❌ (agent must save) | ❌ | ✅ (Memora) | ✅ (Hindsight consolidation) |
| **Reasoning over memory** | ❌ | ❌ | ❌ | ✅ (reflect()) |
| **User-editable** | ✅ all | ✅ MW layer | ⚠️ Memora is vectors | ⚠️ Hindsight is Postgres |
| **Infra** | Python (light) | Python + BH (light) | Python + ChromaDB (medium) | Python + Postgres (heavy) |
| **6GB VM feasible** | ✅ | ✅ | ⚠️ slim mode | ⚠️ slim image only |
| **MCP transport** | stdio | stdio + native | stdio + stdio | stdio + HTTP |

### Recommendation

**Start with Stack 2 (MemoryWiki + Blackhole).** It's the tightest fit:

1. **Blackhole** is already installed — in-session memory and free compaction at zero additional cost
2. **MemoryWiki** adds the missing cross-session layer with project scoping and user-editable files
3. Both are lightweight — Blackhole is native, MemoryWiki is one Python process via stdio
4. No opaque databases — everything is grep-able Markdown

If later you find the agent isn't saving memories reliably, **then** consider adding Memora (Stack 3) for auto-extraction. But start simple — the agent can learn to call `memorywiki_write_session` at session end with proper prompting in AGENTS.md.

---

## Deep-Dive: Memora / Hindsight / Cognee

Detailed assessment of the three remaining options against user constraints.

### 1. Memora (via pi-memora)

**Architecture:** Microsoft Research harmonic memory — each entry has value (not indexed), primary abstraction (indexed summary), and cue anchors (indexed semantic entry points). Storage via ChromaDB (local) or Redis. Retrieval: semantic, prompted (LLM-guided), hybrid (semantic+BM25), GRPO (experimental RL).

**pi-memora wrapper** (csmoe/memora-wrapper):

- Python MCP server exposing: `memora_status`, `memora_remember`, `memora_recall`, `memora_list`, `memora_delete`, `memora_clear`
- Two modes: MCP-only (callable tools) or Pi extension (auto recall/capture hooks)
- Uses `uvx` to run, vendored Memora source bundled in package

**Against user constraints:**

| Criterion | Assessment |
| --- | --- |
| **Project-scoped** | ✅ `PI_MEMORA_SCOPE=project` — one collection per project |
| **Zero injection** | ⚠️ MCP-only mode = zero injection. Extension mode has `before_agent_start` auto-recall (can disable with `PI_MEMORA_AUTORECALL=0`) |
| **Minimal infra** | ⚠️ Python + ChromaDB + `uvx`. Memora base requirements include: pydantic, openai, chromadb, tiktoken, rank-bm25, numpy, nltk, sentence_transformers, torch, transformers, accelerate, peft, bitsandbytes. The research codebase is **heavy** — but pi-memora vendors only what it needs, so actual runtime is lighter (Python + ChromaDB + embedding provider). |
| **User editable** | ❌ Memories stored as ChromaDB vectors, not plain files. No direct user editing. |
| **Pi compatible** | ✅ Via `pi-mcp-extension` (stdio) or native extension |
| **6GB VM feasible** | ⚠️ Possible with slim mode (external embeddings). Full Memora with local models = 1.5-2GB just for the memory process. |
| **Cross-session** | ✅ ChromaDB persists between sessions |

**Verdict:** Good for project-scoped semantic memory. Fails on user-editability (vector DB, not files). Heavy research codebase but pi-memora vendor strips most of it. Requires embedding API key.

### 2. Hindsight

**Architecture:** Biomimetic memory with hierarchical consolidation. Mental Models → Observations → World Facts → Experience Facts. 4 parallel retrieval strategies (semantic, BM25, graph, temporal). Built on PostgreSQL + pgvector with embedded pg0 option.

**Key features:**

- Observation consolidation: related facts auto-merged into durable beliefs with evidence tracking
- `reflect()` operation: LLM reasons over memories (not just retrieval)
- Mission/Directives/Disposition: configure memory bank identity and reasoning style
- MCP server built-in, 27-30 tools, per-bank isolation
- Docker image or `hindsight-local-mcp` (embedded PostgreSQL)

**Against user constraints:**

| Criterion | Assessment |
| --- | --- |
| **Project-scoped** | ✅ Per-bank isolation. Can create one bank per project. MCP single-bank mode scopes all ops to one bank. |
| **Zero injection** | ✅ MCP-only = tools only, no auto-injection. Agent calls `retain`/`recall` explicitly. |
| **Minimal infra** | ❌ Docker container (recommended) or Python + embedded PostgreSQL. Full image: 1.5-2GB RAM. Slim image: 512MB-1GB (external embeddings). Still needs a running server process. |
| **User editable** | ❌ PostgreSQL + pgvector. No plain-file editing. Has web UI (port 9999) for browsing but not direct file editing. |
| **Pi compatible** | ⚠️ MCP via HTTP (`/mcp/bank_id/`), not stdio. Needs `pi-mcp-extension` with HTTP transport. |
| **6GB VM feasible** | ⚠️ Slim image (512MB-1GB) + embedded pg0 is tight but possible. Full image (1.5-2GB) on 6GB VM leaves little room. |
| **Cross-session** | ✅ PostgreSQL persists between sessions |

**Verdict:** Most sophisticated memory system (consolidation, temporal reasoning, reflection). But heaviest infra of the three — requires a persistent server process + PostgreSQL. Not user-editable in plain files. Best for single-project use (one bank = one project concept).

### 3. Cognee

**Architecture:** Knowledge graph memory platform. Documents → raw information → extracted concepts → relationships. Graph RAG (traverse relationships, not just vectors). Default: Kuzu (graph) + LanceDB (vectors) + SQLite (metadata). Production: Neo4j + Postgres/pgvector.

**Key features:**

- Graph-native: relationships between concepts, not just vector similarity
- Multi-modal ingest: PDFs, Office docs, markdown, text, Excel, PowerPoint
- Memory-native API: `remember()`, `recall()`, `forget()`, `improve()`
- Session-aware memory: fast session cache + permanent graph memory
- MCP server with stdio/HTTP/SSE transports
- Single Postgres mode available (no separate graph/vector DB)

**Against user constraints:**

| Criterion | Assessment |
| --- | --- |
| **Project-scoped** | ⚠️ Multi-user/multi-dataset model. Datasets can represent projects, but not natively per-working-directory. |
| **Zero injection** | ✅ MCP-only = tools only (`remember`, `recall`, `forget`). No auto-injection. |
| **Minimal infra** | ❌ Docker compose stack (cognee API + MCP + Neo4j + Postgres + Redis). Even minimal mode needs Python + Kuzu + LanceDB + SQLite running as a server. |
| **User editable** | ❌ Graph database + vector store. No plain-file editing. Has web UI for graph visualization. |
| **Pi compatible** | ✅ Via `pi-mcp-extension` (stdio supported). |
| **6GB VM feasible** | ❌ Full Docker compose (Neo4j + Postgres + Redis + API + MCP) = 3-4GB minimum. Minimal mode (Kuzu + LanceDB + SQLite) still needs a persistent server process ~1GB. |
| **Cross-session** | ✅ Graph + vectors persist between sessions |

**Verdict:** Most powerful for complex knowledge graphs (multi-hop reasoning, relationship traversal). But also the heaviest — designed as a full platform, not a lightweight memory layer. Overkill for single-user coding agent memory. Best for enterprise/document-heavy use cases.

### Summary Comparison

| | Memora (pi-memora) | Hindsight | Cognee |
| --- | --- | --- | --- |
| **Project-scoped** | ✅ Native | ✅ Per-bank | ⚠️ Per-dataset |
| **Zero injection** | ⚠️ (disable auto) | ✅ | ✅ |
| **Minimal infra** | ⚠️ Python+ChromaDB | ❌ Docker+PostgreSQL | ❌ Docker compose stack |
| **User editable** | ❌ Vector DB | ❌ PostgreSQL | ❌ Graph DB |
| **Pi compatible** | ✅ stdio | ⚠️ HTTP only | ✅ stdio |
| **6GB VM** | ⚠️ Possible | ⚠️ Slim only | ❌ Too heavy |
| **Cross-session** | ✅ | ✅ | ✅ |
| **Best for** | Lightweight semantic memory | Temporal reasoning + learning | Complex knowledge graphs |

**None of the three meet the user-editability requirement** — they all store in databases (ChromaDB, PostgreSQL, Neo4j), not plain files. For user-editable memory, MemoryWiki (from the wiki section) remains the only option.

---

## Pi Integration Feasibility

### Pi's Integration Mechanisms

Pi supports three ways to add memory capabilities:

1. **Native extensions** (TypeScript) — loaded via `pi install`, can hook into lifecycle events, register tools, inject context. Best performance, tightest integration.
2. **MCP servers** (via `pi-mcp-extension` or `pi-mcp-adapter`) — any MCP server (stdio, SSE, HTTP) can be connected. Tools auto-discovered. Universal but adds transport overhead.
3. **Custom tooling** — agent calls external scripts/APIs directly. Most flexible, most manual.

### Integration Matrix

| Solution | Method | Setup | Runtime | Effort | Verdict |
| ---------- | -------- | ------- | ------- | -------- | --------- |
| **Blackhole** | ✅ Native extension | `pi install` + config | Zero infra | ⭐ Trivial | Already works. Best for in-session memory + compaction. |
| **pi-memory** | ✅ Native extension | `pi install npm:pi-memory` + `qmd` | qmd binary (local) | ⭐ Trivial | Simplest cross-session memory for Pi. No extraction — agent writes directly. |
| **Pi Native** | ✅ Built-in | None | None | ⭐ None | Basic cross-session. No vector search, limited. |
| **pi-memora (Memora)** | ✅ Native + MCP | `pi install npm:pi-memora` + Python + ChromaDB | ChromaDB + Python process | ⭐⭐ Easy | Research-backed, good retrieval. MCP wrapper exists. |
| **Mem0** | MCP | `npx mem0-mcp` + API key (Platform) or self-host | Vector DB + API | ⭐⭐ Easy | Mature, well-documented MCP. Platform is SaaS; OSS self-hostable. |
| **Graphiti** | MCP | `pip install graphiti` + Neo4j/FalkorDB | Graph DB + Python | ⭐⭐⭐ Medium | Temporal graphs are powerful but require graph DB ops. |
| **Hindsight** | MCP | `hindsight-local-mcp` (Docker or pip) | Postgres (embedded) or full stack | ⭐⭐ Easy | Local MCP is simple. Reflect operation is unique. |
| **Cognee** | MCP | `docker run cognee/cognee-mcp` or `uv run cognee-mcp` | Postgres or full stack | ⭐⭐ Easy | MCP server is mature. Graph RAG + docs ingest. |
| **Zep** | Managed / API | Cloud account or self-host Docker | Proprietary engine or graph DB | ⭐⭐⭐⭐ Heavy | Enterprise-grade. Overkill for single Pi user. |
| **Letta** | N/A | Standalone agent harness | SQLite + Chroma | ⭐⭐⭐⭐⭐ Not feasible | Letta is a full agent platform, not a memory layer. Incompatible with Pi. |
| **LangMem** | N/A | Python SDK for LangGraph | LangGraph store | ⭐⭐⭐⭐⭐ Not feasible | Python-only, LangChain-locked. No MCP, no HTTP API. |
| **Mnemoverse** | REST API | API key + MCP wrapper | SaaS | ⭐⭐⭐ Medium | SaaS-only. Unique learning-from-outcomes but lock-in risk. |
| **Metronix** | MCP | Docker stack (4 services) | 8GB RAM, 24/7 | ⭐⭐⭐⭐ Heavy | Full knowledge base + memory. Heavy infra for single user. |
| **MemoryWiki** | ✅ MCP stdio | `pip install memorywiki` + MCP server | Python process (light) | ⭐⭐ Easy | Project-scoped wiki memory. Best fit for multi-project user. |
| **Agentkeep** | ✅ MCP stdio | `pnpm install` + web app + MCP server | Node.js + web server | ⭐⭐⭐ Medium | Polished web UI for memory browsing/editing. Single vault limitation. |

### Tiered Recommendation

**Tier 1 — Plug and play (no infra):**

- **Blackhole** — in-session memory + free compaction. Use this regardless.
- **pi-memory** — simplest cross-session memory. Agent writes markdown, qmd searches it.
- **Pi Native** — basic cross-session, no setup. Limited but zero cost.

**Tier 2 — Light infra (one service):**

- **Memora (pi-memora)** — research-backed harmonic memory. MCP wrapper exists. Slim mode feasible on 6GB VM (external embeddings). ❌ Not user-editable (ChromaDB vectors).
- **Mem0** — mature, well-documented. MCP via `npx mem0-mcp`.
- **MemoryWiki** — project-scoped wiki memory with cognitive layering. MCP stdio. ✅ Best fit for multi-project, user-editable needs.

**Tier 2.5 — Medium infra (Docker + DB):**

- **Hindsight** — biomimetic with consolidation + temporal reasoning. Slim Docker image ~512MB-1GB + embedded PostgreSQL. ❌ Not user-editable (PostgreSQL). Tight on 6GB VM, possible with slim mode only.
- **Cognee** — graph RAG + knowledge graphs. ❌ Heaviest of the three (Docker compose: Neo4j + Postgres + Redis + API). Not feasible on 6GB VM in full mode; minimal mode (Kuzu + LanceDB + SQLite) ~1GB but still server-based. ❌ Not user-editable (graph DB).

**Tier 3 — Heavy infra (multiple services):**

**Tier 3 — Heavy infra (multiple services):**

- **Graphiti** — temporal graphs. Requires graph DB operations.
- **Metronix** — full knowledge base + memory. 8GB RAM, 4 services.
- **Zep** — enterprise platform. Managed cloud or full self-host.

**Tier 4 — Not feasible with Pi:**

- **Letta** — standalone agent platform, not a memory layer.
- **LangMem** — Python/LangGraph only, no API/MCP.

---

## Comparison Matrix

| Feature | Blackhole | Metronix | Pi Native | Mem0 | Zep | Graphiti | Hindsight | Letta | LangMem | Cognee | Memora | Mnemoverse | pi-memory | MemoryWiki | Agentkeep | mwe-mcp |
| --------- | ----------- | ---------- | ----------- | ------ | ----- | -------- | --------- | ----- | ------- | ------ | ------ | ---------- | --------- | ---------- | --------- | ------- |
| Session compaction | ✅ (free) | ❌ | ✅ (LLM) | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Within-session memory | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Cross-session memory | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Multi-agent memory | ❌ | ✅ | ❌ | ✅ | ✅ | via graphs | via banks | ❌ | via stores | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ✅ |
| Knowledge base ingest | ❌ | ✅ | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ |
| Vector search | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ (qmd) | ✅ | ❌ | ✅ |
| Graph relationships | ❌ | ✅ | ❌ | ✅ (entity) | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ (cue) | ✅ (Hebbian) | ❌ | ✅ (retrieval graph) | ✅ (wikilinks) | ✅ |
| Temporal reasoning | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ✅ | ✅ | ❌ | ❌ | ❌ | ✅ |
| Auto-extraction | ✅ | opt-in | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ (gated) | ❌ | ✅ (REM) |
| Learning from outcomes | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Recall after compaction | ✅ | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Infrastructure | None | Docker (8GB) | None | Vector DB + SQL | Managed/Docker | Graph DB | Docker/SaaS | SQLite+Chroma | Postgres | Postgres | ChromaDB | SaaS only | qmd (local) | Python (light) | Node.js (medium) | Rust 24/7 (heavy) |
| Pi integration | ✅ native | MCP | ✅ built-in | via MCP | via MCP | ✅ MCP | via MCP | N/A | N/A | via MCP | ✅ native | via MCP | ✅ native | ✅ MCP stdio | ✅ MCP stdio | ⚠️ MCP HTTP |
| Open source | ✅ | ✅ | ✅ | ✅ | partial | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ |
| Self-hostable | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ |
| User-editable memory | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ (MemFS) | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ native | ✅ web UI | ✅ dashboard |
| Project-scoped | ❌ | ✅ | ❌ | via scoping | ✅ | via graphs | via banks | ❌ | via stores | ✅ | ✅ | ✅ | ❌ global | ✅ native | ⚠️ single vault | ❌ global wiki |

---

## Key Decision Points

1. **Do you need cross-session memory?** If no → Blackhole alone is sufficient.
2. **Do you need a knowledge base?** (ingesting docs, tickets, specs) If no → Metronix/Cognee/Zep's main advantage disappears.
3. **Do you need multi-agent coordination?** If no → Metronix/Mem0/Zep's agent-to-agent sharing is unused.
4. **What's your infrastructure budget?**
   - **Zero**: pi-memory (qmd), Pi Native
   - **Light**: Memora (ChromaDB), Letta (SQLite+Chroma), Mem0 OSS
   - **Medium**: Graphiti (Neo4j), Hindsight (Docker), Cognee (Postgres)
   - **Heavy**: Metronix (8GB, 4 services), Zep (managed or full stack)
5. **Do you want auto-extraction vs. agent-controlled storage?**
   - Auto-extract: Blackhole, Mem0, Zep, Hindsight, Memora, Cognee
   - Agent-controlled: pi-memory, Metronix (explicit mode)
6. **Do you need temporal reasoning?** ("what was true last March?") → Zep/Graphiti, Hindsight, Memora, Mnemoverse.
7. **Do you want the agent to learn from mistakes?** → Mnemoverse (only one with outcome-based learning).
8. **Must it be self-hosted / fully local?** → Eliminate Mnemoverse (SaaS only), Zep managed. All others are self-hostable.
9. **Pi-native vs. MCP bridge?** Native: Blackhole, pi-memory, pi-memora, Pi Native. MCP: everything else.

---

## Consolidated Recommendation

### For a single Pi user (most common case)

**Stack: Blackhole + pi-memory**

- **Blackhole** handles in-session memory (observations, reflections) and free algorithmic compaction.
- **pi-memory** adds cross-session memory via qmd-indexed markdown files.
- **Why:** Zero infrastructure. Both are native Pi extensions. pi-memory stores what the agent writes — no extraction drift. qmd gives semantic search. Git-tracked.
- **Cost:** Nothing beyond installing two extensions and qmd.
- **Gap:** No auto-extraction (agent must be prompted to write to memory). No graph relationships.

### When you need more

**Add MemoryWiki** if you want project-scoped, user-editable memory:

- `pip install memorywiki` + MCP stdio via `pi-mcp-extension`.
- Native project scoping (`.agent_memory/project` per project).
- Cognitive layering (episodic/semantic/procedural), provenance, user-editable markdown.
- Lightest external option: Python process only.
- **Best fit for multi-project user who needs to see and fix memories.**

**Add Memora** if you want auto-extraction + better retrieval:

- `pi install npm:pi-memora` gives you Memora's harmonic memory via MCP.
- Auto-extracts facts from conversations. Cue-based retrieval is research-proven.
- Adds ChromaDB + Python process to your stack.
- **Limitation:** Not user-editable (vector DB). Slim mode needed on 6GB VM.

**Add Hindsight** if you want reasoning over memory, not just retrieval:

- `hindsight-local-mcp` for local setup. The `reflect()` operation is unique — it reasons over memories with mission/directives/disposition.
- Adds Postgres (embedded) to your stack.
- **Limitation:** Slim Docker image required on 6GB VM (~512MB-1GB). Not user-editable (PostgreSQL). Tight fit.

**Add Cognee** if you need document ingestion + graph RAG:

- `docker run cognee/cognee-mcp` or `uv run cognee-mcp`.
- Ingest PDFs, docs, codebases. Graph-based queries.
- **Limitation:** Heaviest option. Full Docker compose (Neo4j + Postgres + Redis) = 3-4GB. Not feasible on 6GB VM in full mode. Not user-editable (graph DB).

### What NOT to use with Pi

- **Letta** — it's a full agent platform, not a memory layer. Incompatible architecture.
- **LangMem** — Python/LangGraph only. No API, no MCP. Would require writing a custom bridge.
- **Zep (managed)** — enterprise overkill. If you want temporal graphs, use Graphiti OSS instead.
- **Mnemoverse** — interesting research but SaaS-only. Lock-in risk for a single user.
- **Cognee (full stack)** — on a 6GB VM, the Docker compose stack (Neo4j + Postgres + Redis + API) is not feasible. Use only minimal mode or skip entirely.
- **Hindsight (full image)** — on a 6GB VM, the full Docker image (1.5-2GB) leaves insufficient headroom. Use slim image only, or skip.
- **Engram** — requires Go binary, agent doesn't save memories proactively (requires orchestrator prompting). 29 sessions yielded only 1 memory in testing.
- **pi-hippocampus** — requires Ollama with 8B+ model. User's max model size is 4B, so not feasible.

### Architecture summary

```
┌─────────────────────────────────────────────────┐
│  Pi Agent                                       │
│                                                 │
│  ┌──────────┐  ┌───────────┐  ┌──────────────┐ │
│  │Blackhole  │  │ pi-memory │  │ (optional)   │ │
│  │in-session │  │cross-sess.│  │ MCP memory   │ │
│  │+ compaction│  │+ qmd      │  │ Memora/      │ │
│  │native     │  │native     │  │ Hindsight/   │ │
│  └──────────┘  └───────────┘  │ Cognee       │ │
│                               └──────┬───────┘ │
└───────────────────────────────────────┼────────┘
                                        │ MCP
                              ┌─────────▼─────────┐
                              │ External Services  │
                              │ ChromaDB / Postgres│
                              │ Neo4j / etc.       │
                              └────────────────────┘
```

---

## Sources

- Blackhole: <https://github.com/k0valik/pi-blackhole>
- Metronix: <https://github.com/mtrnix/metronix-memory>
- Metronix MCP API: docs/MCP_API.md
- Metronix Pi integration: docs/integrations/pi.md
- Metronix conversation compaction issue: <https://github.com/mtrnix/metronix-memory/issues/343>
- Pi compaction docs: ~/.nvm/versions/node/v25.9.0/lib/node_modules/@earendil-works/pi-coding-agent/docs/compaction.md
- Mem0: <https://github.com/mem0ai/mem0>, <https://docs.mem0.ai/core-concepts/how-it-works>
- Zep: <https://www.getzep.com/>, <https://help.getzep.com/concepts>
- Zep paper: <https://arxiv.org/abs/2501.13956>
- Graphiti: <https://github.com/getzep/graphiti>
- Hindsight: <https://hindsight.vectorize.io/>, <https://github.com/vectorize-io/hindsight>
- Letta: <https://github.com/letta-ai/letta>, <https://docs.letta.com/letta-code/memory/>
- LangMem: <https://langchain-ai.github.io/langmem/>, <https://github.com/langchain-ai/langmem/>
- Cognee: <https://github.com/topoteretes/cognee>, <https://docs.cognee.ai/getting-started/introduction>
- Microsoft Memora: <https://github.com/microsoft/Memora>, <https://arxiv.org/abs/2602.03315>
- pi-memora: <https://www.npmjs.com/package/pi-memora>
- Mnemoverse: <https://mnemoverse.com/>, <https://mnemoverse.com/docs/api/overview>
- pi-memory: <https://github.com/jayzeng/pi-memory/>, <https://www.npmjs.com/package/pi-memory>
- AI Memory Comparison (81 systems): <https://github.com/carsteneu/ai-memory-comparison>
- Agent Memory Atlas: <https://github.com/neoneye/agent-memory-atlas>
- MemoryWiki: <https://github.com/MemoryWiki/MemoryWiki>
- Agentkeep: <https://github.com/victorv2i/agentkeep>
- mwe-mcp: <https://github.com/Fr4nZ82/mwe-mcp>
- wiki-memory: <https://github.com/vladyslavpecherytsia/wiki-memory>
- llm-wiki-agent: <https://github.com/SamurAIGPT/llm-wiki-agent>
