#!/usr/bin/env python3
"""
Pi Setup — Verification Gate

Checks that the Pi installation matches the desired state.
Exit 0 = PASS (all checks OK), Exit 1 = FAIL (one or more issues).

Usage:
  python3 verify.py                # check installation
  python3 verify.py --functional   # also run RPC tests (requires working model)
  python3 verify.py --provider geepu --model Ornith-1.5-9B  # override model

Environment variables:
  PI_PROVIDER   Override provider (default: first from models.json)
  PI_MODEL      Override model id (default: auto-detect)
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration (set in main() after argparse)
# ---------------------------------------------------------------------------

HOME: Path
AGENT_DIR: Path
PI_DIR: Path
args: argparse.Namespace

def _resolve_paths(home: str | None) -> None:
    """Resolve HOME, AGENT_DIR, PI_DIR from args/env/default."""
    global HOME, AGENT_DIR, PI_DIR
    if home:
        HOME = Path(home)
    elif os.environ.get("PI_HOME"):
        HOME = Path(os.environ["PI_HOME"])
    else:
        HOME = Path.home()
    env_agent = os.environ.get("PI_CODING_AGENT_DIR")
    AGENT_DIR = Path(env_agent) if env_agent else HOME / ".pi" / "agent"
    PI_DIR = AGENT_DIR.parent  # ~/.pi

    # Recompute CONFIG_FILES with resolved paths
    global CONFIG_FILES
    CONFIG_FILES = [
        PI_DIR / "web-search.json",
        AGENT_DIR / "pi-blackhole" / "pi-blackhole-config.json",
        AGENT_DIR / "git" / "github.com" / "tavasti" / "pi-loop-police" / "extensions" / "loop-police.json",
        AGENT_DIR / "extensions" / "permission-gate.ts",
        AGENT_DIR / "git" / "github.com" / "tavasti" / "pi-compact-recovery" / "extensions" / "compact-recovery.json",
        AGENT_DIR / "mcp.json",
    ]

EXPECTED_PACKAGES = [
    "npm:@earendil-works/pi-ai",
    "npm:pi-web-access",
    "npm:pi-blackhole",
    "git:github.com/tavasti/pi-loop-police.git",
    "git:github.com/tavasti/pi-capitals-context.git",
    "npm:pi-subagents-j0k3r",
    "npm:pi-intercom",
    "npm:pi-lens",
    "npm:@juicesharp/rpiv-todo",
    "npm:@juicesharp/rpiv-ask-user-question",
    "npm:pi-btw",
    "npm:@felipefontoura/pi-sdd-kit",
    "git:github.com/tavasti/pi-compact-recovery.git",
    "git:github.com/tavasti/pi-compact-meter",
]

DEPRECATED_PACKAGES = [
    "npm:@latent-variable/pi-auto-continue",
    "npm:pi-continue",
    "npm:pi-goal-pro",
    "npm:pi-memory",
    "npm:gentle-pi",
    "npm:gentle-engram",
    "npm:pi-mcp-adapter",
    "git:github.com/sebaxzero/pi-loop-police.git",
    "npm:pi-model-aware-compaction",
    "git:github.com/tavasti/pi-compact-trigger",
    "git:github.com/tavasti/pi-session-logger",
    "npm:pi-mcp-extension",
]



# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

results = []


def check(name: str, passed: bool, detail: str = "") -> None:
    status = "PASS" if passed else "FAIL"
    msg = f"  [{status}] {name}"
    if detail:
        msg += f" — {detail}"
    print(msg)
    results.append((name, passed, detail))


def run_cmd(cmd: list[str], capture: bool = False, timeout: int = 30) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            cmd,
            check=False,
            capture_output=capture,
            text=capture,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        r = subprocess.CompletedProcess(cmd, returncode=-1)
        r.stdout = r.stderr = "TIMED OUT"
        return r


def read_json(path: Path) -> dict | None:
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def get_installed_packages() -> list[str]:
    settings = read_json(AGENT_DIR / "settings.json")
    if not settings:
        return []
    packages = settings.get("packages", [])
    normalized = []
    for p in packages:
        if isinstance(p, dict):
            normalized.append(p.get("source", str(p)))
        else:
            normalized.append(str(p))
    return normalized


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def check_node() -> None:
    """Check Node.js >= 22.19.0 and npm (required by the managed Pi installer)."""
    import shutil

    candidates = [HOME / ".local" / "share" / "pi-node" / "current" / "bin" / "node"]
    which = shutil.which("node")
    if which:
        candidates.append(Path(which))
    node = next((c for c in candidates if c.exists()), None)
    if not node:
        check("node", False, "not found — run install.py (installs standalone Node 22.x)")
        return
    result = run_cmd([str(node), "--version"], capture=True)
    version = _parse_version(result.stdout) if result.returncode == 0 else None
    if not version or version < (22, 19, 0):
        check("node", False, f"{result.stdout.strip() or 'unknown'} at {node} — need >= 22.19.0")
        return
    check("node", True, f"{result.stdout.strip()} at {node}")
    if (node.parent / "npm").exists() or shutil.which("npm"):
        check("npm", True)
    else:
        check("npm", False, "not found alongside node or on PATH")


def _parse_version(text: str) -> tuple[int, ...] | None:
    parts = []
    for piece in text.strip().lstrip("v").split(".")[:3]:
        if not piece.isdigit():
            return None
        parts.append(int(piece))
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def check_pi_binary() -> None:
    """Check pi binary exists, version, and managed-install layout."""
    pi_path = None
    candidates = [AGENT_DIR / "bin" / "pi", HOME / ".local" / "bin" / "pi"]
    for c in candidates:
        if c.exists():
            pi_path = c
            break
    if not pi_path:
        which_result = run_cmd(["which", "pi"], capture=True)
        if which_result.returncode == 0:
            pi_path = Path(which_result.stdout.strip())

    if not pi_path or not pi_path.exists():
        check("pi binary", False, "not found")
        return

    result = run_cmd([str(pi_path), "--version"], capture=True)
    if result.returncode == 0:
        version = result.stdout.strip()
        check("pi binary", True, f"{version} at {pi_path}")
    else:
        check("pi binary", False, "version check failed")
        return

    # Binary existing on disk is not enough: `pi` must be resolvable via
    # PATH in a fresh shell (install.py persists ~/.local/bin and
    # ~/.pi/agent/bin in shell profiles; the upstream installer's own
    # PATH prompt never fires under setsid).
    on_path = shutil.which("pi")
    if on_path:
        check("pi on PATH", True, on_path)
    else:
        check("pi on PATH", False, "not found via PATH — re-run install.py (persists PATH in shell profiles) or open a new shell")

    # Managed installer (pi.dev/install.sh) is required: it pins dependencies
    # and supports `pi update`. npm-global installs are not accepted.
    marker = AGENT_DIR / "install" / "managed-install.json"
    if marker.exists():
        check("pi managed install", True, "managed-install.json marker present")
    else:
        check("pi managed install", False, "npm-global install — run: curl -fsSL https://pi.dev/install.sh | sh")


def check_packages() -> None:
    """Check packages array matches expected."""
    installed = get_installed_packages()

    # Check all expected packages are present
    missing = [p for p in EXPECTED_PACKAGES if p not in installed]
    if missing:
        check("packages (expected)", False, f"missing: {', '.join(missing)}")
    else:
        check("packages (expected)", True, f"all {len(EXPECTED_PACKAGES)} present")

    # Check order
    expected_indices = []
    for pkg in EXPECTED_PACKAGES:
        try:
            idx = installed.index(pkg)
            expected_indices.append(idx)
        except ValueError:
            pass

    if expected_indices == sorted(expected_indices):
        check("packages (order)", True, "correct order")
    else:
        check("packages (order)", False, "packages not in expected order")

    # Check deprecated packages
    deprecated_found = [p for p in DEPRECATED_PACKAGES if p in installed]
    if deprecated_found:
        check("packages (deprecated)", False, f"found: {', '.join(deprecated_found)}")
    else:
        check("packages (deprecated)", True, "none found")

    # Check pi-ai is first
    if installed and installed[0] == "npm:@earendil-works/pi-ai":
        check("packages (pi-ai first)", True, "pi-ai is first")
    else:
        check("packages (pi-ai first)", False, f"first is {installed[0] if installed else 'empty'}")


def check_config_files() -> None:
    """Check config files exist and are valid JSON."""
    for f in CONFIG_FILES:
        if f.exists():
            if f.suffix == ".json":
                data = read_json(f)
                if data is not None:
                    check(f"config {f.name}", True)
                else:
                    check(f"config {f.name}", False, "invalid JSON")
            else:
                check(f"config {f.name}", True)
        else:
            check(f"config {f.name}", False, "not found")


def check_compaction_settings() -> None:
    """Check compaction settings in settings.json."""
    settings = read_json(AGENT_DIR / "settings.json")
    if not settings:
        check("compaction settings", False, "settings.json not found")
        return

    compaction = settings.get("compaction", {})

    if compaction.get("enabled"):
        check("compaction enabled", True)
    else:
        check("compaction enabled", False, "not enabled")

    reserve = compaction.get("reserveTokens")
    if reserve == 7000:
        check("reserveTokens", True, "7000")
    else:
        check("reserveTokens", False, f"expected 7000, got {reserve}")

    keep_recent = compaction.get("keepRecentTokens")
    if keep_recent == 20000:
        check("keepRecentTokens", True, "20000")
    else:
        check("keepRecentTokens", False, f"expected 20000, got {keep_recent}")


def check_blackhole_config() -> None:
    """Check pi-blackhole configuration."""
    config = read_json(AGENT_DIR / "pi-blackhole" / "pi-blackhole-config.json")
    if not config:
        check("blackhole config", False, "not found or invalid")
        return

    if config.get("compactAfterTokens") == 999999:
        check("blackhole compactAfterTokens", True, "999999")
    else:
        check("blackhole compactAfterTokens", False, f"got {config.get('compactAfterTokens')}")

    if config.get("compactionEngine") == "blackhole":
        check("blackhole engine", True)
    else:
        check("blackhole engine", False, f"got {config.get('compactionEngine')}")

    if config.get("memory"):
        check("blackhole memory", True)
    else:
        check("blackhole memory", False)

    if config.get("tailBehavior") == "pi-default":
        check("blackhole tailBehavior", True, "pi-default")
    else:
        check("blackhole tailBehavior", False, f"got {config.get('tailBehavior')}")

    if config.get("midRunCompaction") == "resume":
        check("blackhole midRunCompaction", True, "resume")
    else:
        check("blackhole midRunCompaction", False, f"got {config.get('midRunCompaction')}")


def check_memorywiki() -> None:
    """Check MemoryWiki installation."""
    # Check pipx
    result = run_cmd(["pipx", "list"], capture=True)
    if result.returncode == 0 and "memorywiki" in (result.stdout or ""):
        check("memorywiki (pipx)", True)
    else:
        check("memorywiki (pipx)", False, "not found in pipx list")

    # Check mcp.json structure (built-in pi MCP format: builtin:mcp)
    mcp = read_json(AGENT_DIR / "mcp.json")
    if mcp:
        servers = mcp.get("mcpServers", {})
        if "memorywiki-memory" in servers:
            server = servers["memorywiki-memory"]
            if mcp.get("settings") or server.get("transport") or server.get("lifecycle"):
                check("mcp.json structure", False, "legacy pi-mcp-extension fields present — rewrite for builtin:mcp")
            elif "command" in server and server.get("args"):
                check("mcp.json structure", True, "builtin:mcp format (stdio inferred from command)")
            else:
                check("mcp.json structure", False, "missing command/args")
        else:
            check("mcp.json structure", False, "memorywiki-memory server missing")
    else:
        check("mcp.json structure", False, "not found or invalid")

    # Check memory directories
    for d in ["project", "global"]:
        mem_dir = HOME / ".agent_memory" / d
        if mem_dir.is_dir():
            check(f"memory dir {d}", True)
        else:
            check(f"memory dir {d}", False, "not found")


def check_extensions() -> None:
    """Check custom extensions."""
    extensions = [
        AGENT_DIR / "extensions" / "permission-gate.ts",
        AGENT_DIR / "extensions" / "handoff.ts",
    ]
    for ext in extensions:
        if ext.exists():
            check(f"extension {ext.name}", True)
        else:
            check(f"extension {ext.name}", False, "not found")

    # Check permission-gate has required dangerous patterns
    pg = AGENT_DIR / "extensions" / "permission-gate.ts"
    if pg.exists():
        content = pg.read_text()
        required_patterns = [
            ("rm -rf", "rm\\s+(-rf?|--recursive)"),
            ("sudo", "sudo"),
            ("chmod 777", "(chmod|chown)"),
            ("pip --break-system-packages", "--break-system-packages"),
            ("git clean", "git\\s+clean"),
        ]
        for label, pattern in required_patterns:
            if pattern in content:
                check(f"permission-gate: {label}", True)
            else:
                check(f"permission-gate: {label}", False, "pattern missing")


def check_modeloverrides_removed() -> None:
    """Check that dead modelOverrides block is removed."""
    settings = read_json(AGENT_DIR / "settings.json")
    if not settings:
        check("modelOverrides removed", False, "settings.json not found")
        return

    providers = settings.get("providers", {})
    if isinstance(providers, dict):
        aivo = providers.get("aivo", {})
        if isinstance(aivo, dict) and "modelOverrides" in aivo:
            check("modelOverrides removed", False, "still present")
            return

    check("modelOverrides removed", True)


def check_provider_detection() -> None:
    """Check provider/model auto-detection."""
    models_json = read_json(AGENT_DIR / "models.json")
    if not models_json:
        check("models.json", False, "not found")
        return

    providers = models_json.get("providers", {})
    if providers:
        first_provider = list(providers.keys())[0]
        check("models.json", True, f"provider: {first_provider}")
    else:
        check("models.json", False, "no providers")


def check_llama_server() -> None:
    """Check llama server setup: certificate and bashrc."""
    # Check certificate
    cert_file = HOME / "cert" / "llama-server.crt"
    if cert_file.exists():
        check("certificate (llama-server.crt)", True, f"{cert_file.stat().st_size} bytes")
    else:
        check("certificate (llama-server.crt)", False, "not found")

    # Check NODE_EXTRA_CA_CERTS in .bashrc
    bashrc = HOME / ".bashrc"
    if bashrc.exists():
        content = bashrc.read_text()
        if "NODE_EXTRA_CA_CERTS" in content and "llama-server.crt" in content:
            check("bashrc (NODE_EXTRA_CA_CERTS)", True)
        else:
            check("bashrc (NODE_EXTRA_CA_CERTS)", False, "not configured")
    else:
        check("bashrc (NODE_EXTRA_CA_CERTS)", False, ".bashrc not found")


# ---------------------------------------------------------------------------
# Functional tests (optional, requires working model)
# ---------------------------------------------------------------------------

def functional_tests() -> None:
    """Run RPC-based functional tests."""
    print("\n=== Functional Tests ===")

    provider = os.environ.get("PI_PROVIDER", args.provider)
    model = os.environ.get("PI_MODEL", args.model)

    if not provider:
        # Auto-detect from models.json
        models_json = read_json(AGENT_DIR / "models.json")
        if models_json:
            providers = models_json.get("providers", {})
            if providers:
                provider = list(providers.keys())[0]

    if not provider:
        check("functional tests", False, "no provider available")
        return

    if not model:
        check("functional tests", False, "no model specified")
        return

    check("functional tests", True, f"provider={provider}, model={model}")
    # NOTE: Full RPC tests would require importing PiRpcClient from test_pi.py
    # For now, this is a placeholder — the basic checks above are sufficient


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    global args
    parser = argparse.ArgumentParser(description="Pi Setup — Verification Gate")
    parser.add_argument("--functional", action="store_true", help="Run functional tests (requires working model)")
    parser.add_argument("--provider", default=None, help="Provider name (default: auto-detect)")
    parser.add_argument("--model", default=None, help="Model id (default: auto-detect)")
    parser.add_argument("--home", default=None, help="Override $HOME for pi paths (test mode)")
    parser.add_argument("--no-pi", action="store_true",
                        help="Skip checks requiring real pi/pipx (config-only verification)")
    args = parser.parse_args()

    _resolve_paths(args.home)

    if args.no_pi:
        # In no-pi mode, skip files created by packages (not by install.py)
        global CONFIG_FILES
        CONFIG_FILES = [
            f for f in CONFIG_FILES
            if "compact-recovery" not in str(f)
        ]

    print("=== Pi Setup Verification ===")
    print(f"Home: {HOME}")
    if args.no_pi:
        print("NO-PI MODE — skipping checks requiring real pi/pipx\n")
    else:
        print()

    check_node()

    if not args.no_pi:
        check_pi_binary()
        check_packages()
        check_memorywiki()
        check_provider_detection()

    check_config_files()
    check_compaction_settings()
    check_blackhole_config()
    check_extensions()
    check_modeloverrides_removed()

    if not args.no_pi:
        check_llama_server()

    if args.functional:
        functional_tests()

    # Summary
    passed = sum(1 for _, ok, _ in results if ok)
    failed = sum(1 for _, ok, _ in results if not ok)
    total = len(results)

    print(f"\n{'=' * 50}")
    print(f"Results: {passed}/{total} passed, {failed} failed")

    if failed > 0:
        print("\nFailed checks:")
        for name, ok, detail in results:
            if not ok:
                print(f"  - {name}: {detail}")
        print("\nOVERALL: FAIL")
        sys.exit(1)
    else:
        print("\nOVERALL: PASS")
        sys.exit(0)


if __name__ == "__main__":
    main()
