# Pi Setup

Run `python3 install.py` to install everything. Run `python3 verify.py` to verify.

## Quick Start

```bash
python3 install.py        # install/configure everything
python3 verify.py         # verify installation (exit 0 = PASS)
```

## Options

| Option | Description |
| -------- | ------------- |
| `install.py --dry-run` | Show what would be done |
| `install.py --skip-pi` | Skip pi installation (assume it exists) |
| `install.py --skip-pipx` | Skip pipx/MemoryWiki installation |
| `verify.py --functional` | Run RPC tests (requires working model) |
| `verify.py --provider X` | Override provider name |
| `verify.py --model Y` | Override model id |

## What is Installed

- **pi** — via npm (`@earendil-works/pi-coding-agent`)
- **MemoryWiki** — via pipx with `[mcp]` extra (cross-session memory)
- **15 packages** — pi-ai, pi-blackhole, pi-loop-police, pi-sdd-kit, etc.
- **Config files** — settings.json, pi-blackhole-config.json, loop-police.json, mcp.json, web-search.json
- **Extensions** — permission-gate.ts, handoff.ts

## Environment Variables

| Variable | Description |
| ---------- | ------------- |
| `PI_HOME` | Override home directory (default: `$HOME`) |
| `PI_CODING_AGENT_DIR` | Override agent dir (default: `$PI_HOME/.pi/agent`) |
| `PI_PROVIDER` | Override provider for verify (default: auto-detect) |
| `PI_MODEL` | Override model for verify (default: auto-detect) |

## Troubleshooting

See [doc/troubleshooting.md](doc/troubleshooting.md)

## Reference

See [doc/INSTALL_REFERENCE.md](doc/INSTALL_REFERENCE.md) for full details, config explanations, and command reference.
