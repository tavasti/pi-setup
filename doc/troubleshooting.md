# Troubleshooting

## Pi installer: "No terminal detected; install Node.js 22.19.0 or newer and npm"

Node.js ≥ 22.19.0 or npm was missing/too old, and `install.py` runs the Pi installer under `setsid` (no `/dev/tty`), so the installer's own Node-install prompt could not ask. Fixed by ensuring Node first in `install.py`'s Prerequisites phase (standalone Node 22.x in `~/.local/share/pi-node`, with a prompt if an existing Node needs upgrading). If it recurs: `node --version` / `npm --version`, then re-run `python3 install.py` (or `--install-node-standalone` to skip the prompt). `apt`'s Node 20.x is below the floor.

## Cannot find module .../pi-ai/dist/index.js/compat

Pi is too old. Run `pi update` and restart.

## Cannot find module @earendil-works/pi-ai

Install pi-ai first, then the affected packages. If pi won't start, temporarily remove `npm:pi-web-access` and `npm:pi-blackhole` from `~/.pi/agent/settings.json`, install pi-ai, then re-add them.

## Web search not working

Check `~/.pi/web-search.json` has `workflow: "none"`.

## SDD skills not loading

Check `.atl/skill-registry.md` exists in your project, or manually load skills via the agent.

## Compaction not working

Verify:

1. pi-blackhole config exists at `~/.pi/agent/pi-blackhole/pi-blackhole-config.json`
2. Pi's native compaction is enabled in settings.json
3. `reserveTokens` is set in settings.json

## Request timed out mid-generation on a local model

The `httpIdleTimeoutMs` idle gap (default 5 min = 300000ms) fired while the model was still thinking/generating.

**Fix:** Raise it in `~/.pi/agent/settings.json`:

```json
"httpIdleTimeoutMs": 600000
```

Requires pi restart to take effect. Note the gap is between wire chunks, not total generation time — a 20-minute continuous stream never trips it.

## pipx inspect not found

pipx 1.17.2 removed the `inspect` subcommand. Use `pipx list` instead, or find the python path directly:

```bash
ls ~/.local/share/pipx/venvs/memorywiki/bin/python
```

## permission-gate.ts copy fails with "cp: cannot stat"

The find command assumes `~/.nvm` — but pi may be at `~/.local/lib/node_modules`. Find it manually:

```bash
find ~/.local/lib/node_modules/@earendil-works/pi-coding-agent/examples/extensions/ -name permission-gate.ts
```

## MemoryWiki MCP fails with "entry point is memorywiki_mcp.cli:main"

Ensure mcp.json uses:

```json
"args": ["-m", "memorywiki_mcp", "--transport", "stdio"]
```

The console script `memorywiki-mcp` also works as a direct command.

## MemoryWiki creates .agent_memory in site-packages

This happens when `MEMORY_PROJECT_ROOT` is unset or empty. Ensure mcp.json has:

```json
"MEMORY_PROJECT_ROOT": "/home/username/.agent_memory/project"
```

Use absolute paths — pi's built-in MCP expands `${VAR}` in env values, but absolute paths in `command` and `env` are unambiguous and what install.py writes.

## Compaction fires too often on small models

On models with small context windows (e.g., 50k), the default compaction settings may be too aggressive. This is a known issue being addressed separately (small-model compaction tuning).

Temporary workaround: lower `reserveTokens` and `keepRecentTokens` proportionally to your model's contextWindow.
