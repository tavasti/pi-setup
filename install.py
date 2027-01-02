#!/usr/bin/env python3
"""
Pi Setup — Full Bootstrap Installer

Installs and configures Pi from any state:
  - Prerequisites: python3, pipx
  - Pi binary (managed installer from pi.dev; npm installs are auto-migrated)
  - MemoryWiki (via pipx with [mcp] extra)
  - All packages in correct order
  - All config files
  - Custom extensions
  - Cleanup of deprecated artifacts

Usage:
  python3 install.py              # install everything
  python3 install.py --dry-run    # show what would be done
  python3 install.py --skip-pi    # skip pi installation
  python3 install.py --skip-pipx  # skip pipx installation

Environment variables:
  PI_HOME           Override $HOME for pi paths (default: $HOME)
  PI_CODING_AGENT_DIR  Override agent dir (default: $PI_HOME/.pi/agent)

Node.js: the managed Pi installer requires Node >= 22.19.0 and npm. If Node
is missing, install.py downloads the standalone Node 22.x tarball to
~/.local/share/pi-node (no sudo). If an existing Node is too old, install.py
asks what to do (standalone alongside / abort / upgrade in place) unless
--install-node-standalone is given.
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

# Packages to uninstall (deprecated)
UNINSTALL_PACKAGES = [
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
    "git:github.com/k0valik/pi-blackhole.git",
    "npm:pi-mcp-extension",
]

# Packages to install (in order — pi-ai must be first)
INSTALL_PACKAGES = [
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

# Files to remove (computed after paths are resolved)
def get_remove_files() -> list[Path]:
    return [
        AGENT_DIR / "extensions" / "summarize.ts",
        AGENT_DIR / "extensions" / "todo.ts",
        AGENT_DIR / "extensions" / "db0",
        AGENT_DIR / "extensions" / "db0.sqlite",
        AGENT_DIR / "db0.sqlite",
        AGENT_DIR / "extensions" / "plan-mode",
        AGENT_DIR / "memory",
        HOME / "go" / "bin" / "engram",
    ]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def log(msg: str) -> None:
    print(f"[install] {msg}")


def error(msg: str) -> None:
    print(f"[ERROR] {msg}", file=sys.stderr)


def _get_env(use_home: bool) -> dict[str, str] | None:
    """Get environment override for subprocess calls.

    When use_home is True and --home is set, returns a copy of os.environ
    with HOME overridden. Must include full env since subprocess.run
    replaces the environment entirely when env is provided.
    """
    if use_home and args.home:
        import os
        env = dict(os.environ)
        env["HOME"] = str(HOME)
        return env
    return None


def run_cmd(cmd: list[str], check: bool = True, capture: bool = False, use_home_env: bool = False, timeout: int = 300) -> subprocess.CompletedProcess:
    """Run a command, optionally checking the exit code.

    Args:
        check: If True and the command fails (non-zero exit), log error and sys.exit(1).
               If False, log error but continue execution.
        use_home_env: When True and --home is set, pass HOME=<test_home> to subprocess.
                      Use for pi/pipx commands that resolve paths from $HOME.
        timeout: Timeout in seconds. Package install/uninstall can take 7+ minutes.
    """
    if args.dry_run:
        log(f"DRY-RUN: {' '.join(cmd)}")
        result = subprocess.CompletedProcess(cmd, returncode=0)
        result.stdout = b""
        result.stderr = b""
        return result

    env = _get_env(use_home_env)
    try:
        result = subprocess.run(
            cmd,
            check=False,
            capture_output=capture,
            text=capture,
            timeout=timeout,
            env=env,
        )
        if check and result.returncode != 0:
            error(f"Command failed (exit {result.returncode}): {' '.join(cmd)}")
            if capture and result.stderr:
                error(f"stderr: {result.stderr.strip()}")
            sys.exit(1)
        elif not check and result.returncode != 0:
            log(f"WARNING: command returned {result.returncode}: {' '.join(cmd)}")
            if capture and result.stderr:
                log(f"  stderr: {result.stderr.strip()[:200]}")
        return result
    except subprocess.TimeoutExpired:
        error(f"Command timed out after {timeout}s: {' '.join(cmd)}")
        if check:
            sys.exit(1)
        # check=False: log and return a failed result, don't kill the install
        r = subprocess.CompletedProcess(cmd, returncode=-1)
        r.stdout = r.stderr = "TIMED OUT"
        return r
    except FileNotFoundError:
        error(f"Command not found: {cmd[0]}")
        sys.exit(1)


def file_exists(path: Path) -> bool:
    return path.exists()


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def write_json(path: Path, data: dict) -> None:
    if args.dry_run:
        log(f"DRY-RUN: would write {path}")
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        log(f"Created {path}")
    except OSError as e:
        error(f"Cannot write {path}: {e}")


def read_settings() -> dict:
    return read_json(AGENT_DIR / "settings.json")


def write_settings(data: dict) -> None:
    write_json(AGENT_DIR / "settings.json", data)


def get_installed_packages() -> list[str]:
    """Get list of installed packages from settings.json."""
    settings = read_settings()
    packages = settings.get("packages", [])
    # Normalize: extract source if object, else use string as-is
    normalized = []
    for p in packages:
        if isinstance(p, dict):
            normalized.append(p.get("source", str(p)))
        else:
            normalized.append(str(p))
    return normalized


def find_pi_binary() -> Path | None:
    """Find the pi binary."""
    candidates = [
        AGENT_DIR / "bin" / "pi",
        HOME / ".local" / "bin" / "pi",
        shutil.which("pi"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    return None


def find_pipx_python() -> Path | None:
    """Find the python binary used by pipx for memorywiki."""
    # Common pipx locations
    candidates = [
        HOME / ".local" / "share" / "pipx" / "venvs" / "memorywiki" / "bin" / "python",
        HOME / ".local" / "share" / "pipx" / "venvs" / "memorywiki" / "bin" / "python3",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def find_pipx_site_packages() -> Path | None:
    """Find the site-packages directory for memorywiki in pipx."""
    python_path = find_pipx_python()
    if python_path:
        # Run python -c to get site-packages
        result = run_cmd(
            [str(python_path), "-c", "import site; print(site.getsitepackages()[0])"],
            capture=True,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip())
    return None


# ---------------------------------------------------------------------------
# Phases
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Node.js prerequisite
#
# The managed Pi installer (pi.dev/install.sh) requires Node >= 22.19.0 and
# npm, and its Node-install fallback is gated on /dev/tty. install.py runs
# the installer under setsid (no controlling terminal) so its prompts take
# defaults — which would make that fallback abort with "No terminal
# detected". So Node must be ensured here, before phase_install_pi().
# ---------------------------------------------------------------------------

MIN_NODE_VERSION = (22, 19, 0)
NODE_DIST_BASE = "https://nodejs.org/dist/latest-v22.x"


def _parse_version(text: str) -> tuple[int, ...] | None:
    """Parse 'v22.19.0' / '22.19.0' into a comparable tuple, else None."""
    text = text.strip().lstrip("v")
    parts = []
    for piece in text.split(".")[:3]:
        if not piece.isdigit():
            return None
        parts.append(int(piece))
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def _node_version_ok(version: tuple[int, ...] | None) -> bool:
    return version is not None and version >= MIN_NODE_VERSION


def _standalone_node_base() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / "pi-node"
    return HOME / ".local" / "share" / "pi-node"


def _standalone_node_bin() -> Path:
    return _standalone_node_base() / "current" / "bin"


def _run_version(binary: Path) -> str | None:
    try:
        result = subprocess.run(
            [str(binary), "--version"], capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _find_node() -> tuple[Path | None, tuple[int, ...] | None]:
    """Prefer an existing standalone install, then PATH."""
    candidates = [_standalone_node_bin() / "node"]
    which = shutil.which("node")
    if which:
        candidates.append(Path(which))
    for candidate in candidates:
        if candidate.exists():
            version_text = _run_version(candidate)
            if version_text:
                return candidate, _parse_version(version_text)
    return None, None


def _npm_available(node: Path | None) -> bool:
    if node and (node.parent / "npm").exists():
        return True
    return shutil.which("npm") is not None


def _prepend_path(bin_dir: Path) -> None:
    parts = os.environ.get("PATH", "").split(os.pathsep)
    if str(bin_dir) not in parts:
        os.environ["PATH"] = os.pathsep.join([str(bin_dir), *parts])


def _install_node_standalone() -> None:
    """Download, verify, and extract official Node 22.x (no sudo)."""
    import hashlib
    import platform
    import tarfile
    import tempfile

    system = platform.system().lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(
        platform.machine().lower()
    )
    if system not in ("linux", "darwin") or not arch:
        error(f"Unsupported platform for standalone Node install: {system}/{platform.machine()}")
        sys.exit(1)
    suffix = f"-{system}-{arch}.tar.xz"

    base = _standalone_node_base()
    tmpdir = Path(tempfile.mkdtemp(prefix="pi-node-"))
    try:
        if not shutil.which("curl"):
            error("curl is required to download standalone Node.js")
            sys.exit(1)
        log(f"Downloading Node.js 22.x for {system}-{arch}...")
        shasums = tmpdir / "SHASUMS256.txt"
        run_cmd(["curl", "-fsSL", f"{NODE_DIST_BASE}/SHASUMS256.txt", "-o", str(shasums)])
        node_file = None
        expected = None
        for line in shasums.read_text().splitlines():
            digest, _, name = line.partition(" ")
            name = name.strip().lstrip("*")
            if name.startswith("node-v") and name.endswith(suffix):
                node_file, expected = name, digest.strip()
                break
        if not node_file or not expected:
            error(f"No Node 22.x binary for {system}-{arch} in {NODE_DIST_BASE}")
            sys.exit(1)
        archive = tmpdir / node_file
        run_cmd(["curl", "-fsSL", f"{NODE_DIST_BASE}/{node_file}", "-o", str(archive)])
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if digest != expected:
            error(f"Node download checksum mismatch for {node_file}")
            sys.exit(1)
        base.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "r:xz") as tf:
            members = tf.getmembers()
            for member in members:
                target = (base / member.name).resolve()
                if not target.is_relative_to(base.resolve()):
                    error(f"Refusing unsafe tar member: {member.name}")
                    sys.exit(1)
            # filter="data" additionally rejects absolute paths / traversal
            tf.extractall(base, members=members, filter="data")
        dest = base / node_file.removesuffix(".tar.xz")
        current = base / "current"
        if current.is_symlink() or current.exists():
            current.unlink() if current.is_symlink() else shutil.rmtree(current)
        current.symlink_to(dest.name, target_is_directory=True)
    except SystemExit:
        raise
    except Exception as e:  # network / extract failures
        error(f"Standalone Node install failed: {e}")
        sys.exit(1)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    _prepend_path(_standalone_node_bin())
    node, version = _find_node()
    if not node or not _node_version_ok(version) or not _npm_available(node):
        error("Standalone Node installed but node/npm still not usable")
        sys.exit(1)
    log(f"Node.js installed: {_run_version(node)} at {node} (npm available)")
    log(f"Standalone Node is added to PATH by the pi launcher itself; add {_standalone_node_bin()} to your profile only for direct node/npm use")


def _try_upgrade_node_in_place() -> None:
    """Best-effort package-manager upgrade; caller re-checks afterwards."""
    if shutil.which("apt-get"):
        run_cmd(["sudo", "apt-get", "update"], check=False)
        run_cmd(["sudo", "apt-get", "install", "-y", "nodejs", "npm"], check=False)
    elif shutil.which("brew"):
        run_cmd(["brew", "upgrade", "node"], check=False)
    elif shutil.which("apk"):
        run_cmd(["sudo", "apk", "add", "--update-cache", "nodejs", "npm"], check=False)
    else:
        error("No supported package manager (apt-get/brew/apk) for in-place Node upgrade")
        sys.exit(1)


def _prompt_node_upgrade(node: Path, version: tuple[int, ...] | None) -> None:
    """Ask the user what to do when an existing Node needs upgrading."""
    found = _run_version(node) or "unknown"
    if not sys.stdin.isatty():
        error(
            f"Node.js {found} at {node} is too old (need >= 22.19.0) and install.py "
            "is not interactive, so it cannot ask what to do. Re-run with "
            "--install-node-standalone, or upgrade Node manually."
        )
        sys.exit(1)
    print(f"\n[install] Node.js {found} at {node} is too old (need >= 22.19.0).", flush=True)
    print("[install] What should I do?", flush=True)
    print("  [1] Install standalone Node 22.x alongside it (recommended, no sudo)", flush=True)
    print("  [2] Abort — I will upgrade Node myself", flush=True)
    print("  [3] Try upgrading the existing install in place (apt/brew/apk)", flush=True)
    try:
        choice = input("[install] Choice [1]: ").strip() or "1"
    except EOFError:
        choice = "1"
    if choice == "2":
        error("Aborted by user: upgrade Node.js to >= 22.19.0, then re-run install.py")
        sys.exit(1)
    if choice == "3":
        _try_upgrade_node_in_place()
        node2, version2 = _find_node()
        if node2 and _node_version_ok(version2) and _npm_available(node2):
            log(f"Node.js upgraded in place: {_run_version(node2)}")
            return
        error(
            f"In-place upgrade did not reach Node >= 22.19.0 (still {_run_version(node2) if node2 else 'not found'}). "
            "Re-run with --install-node-standalone."
        )
        sys.exit(1)
    if choice != "1":
        log(f"Unknown choice {choice!r} — installing standalone Node 22.x")
    _install_node_standalone()


def phase_ensure_node() -> None:
    """Ensure Node.js >= 22.19.0 and npm, before the setsid Pi installer."""
    if args.skip_pi:
        log("Skipping Node.js check (--skip-pi)")
        return
    if args.dry_run:
        node, version = _find_node()
        log(f"DRY-RUN: Node check (found: {_run_version(node) if node else 'none'})")
        return
    node, version = _find_node()
    if node and _node_version_ok(version) and _npm_available(node):
        log(f"Node.js: {_run_version(node)} at {node} (npm available)")
        return
    if not node:
        # Nothing to upgrade — standalone install needs no decision.
        log("Node.js not found, installing standalone Node 22.x...")
        _install_node_standalone()
        return
    if getattr(args, "install_node_standalone", False):
        log(f"Node.js {_run_version(node)} is too old/missing npm — installing standalone (--install-node-standalone)")
        _install_node_standalone()
        return
    _prompt_node_upgrade(node, version)


def phase_prerequisites() -> None:
    """Ensure python3, Node.js/npm, and pipx are available."""
    log("=== Phase: Prerequisites ===")

    # Check python3
    result = run_cmd(["python3", "--version"], capture=True, check=False)
    if result.returncode != 0:
        error("python3 is required but not found")
        sys.exit(1)
    log(f"python3: {result.stdout.strip()}")

    # Node.js/npm — must precede phase_install_pi() (setsid Pi installer).
    phase_ensure_node()

    # Check pipx
    if args.skip_pipx:
        log("Skipping pipx (--skip-pipx)")
        return

    result = run_cmd(["which", "pipx"], capture=True, check=False)
    if result.returncode == 0:
        pipx_version = run_cmd(["pipx", "--version"], capture=True, check=False)
        log(f"pipx: {pipx_version.stdout.strip()}")
        return

    # Install pipx
    log("pipx not found, installing...")

    # Try apt first
    result = run_cmd(["sudo", "apt-get", "install", "-y", "pipx"], capture=True, check=False)
    if result.returncode == 0:
        log("pipx installed via apt")
        return

    # Fallback: get-pip.py + pip install pipx
    log("apt install failed, trying get-pip.py...")
    run_cmd(["python3", "-m", "ensurepip", "--upgrade"], check=False)
    run_cmd(["python3", "-m", "pip", "install", "--user", "pipx"], check=False)
    log("pipx installed via pip")


def is_managed_pi_install() -> bool:
    """True if pi is a managed installation (from pi.dev/install.sh).

    The managed installer writes a marker into <agent dir>/install/.
    npm-global installs have no marker and don't pin transitive dependencies.
    """
    return (AGENT_DIR / "install" / "managed-install.json").exists()


def phase_install_pi() -> None:
    """Install pi via the managed installer; migrate npm installs."""
    log("=== Phase: Install Pi ===")

    if args.skip_pi:
        log("Skipping pi installation (--skip-pi)")
        return

    pi_binary = find_pi_binary()
    if pi_binary and is_managed_pi_install():
        result = run_cmd([str(pi_binary), "--version"], capture=True, check=False, use_home_env=True)
        log(f"pi already installed (managed): {result.stdout.strip()}")
        return

    # Managed installer auto-detects a legacy npm-global pi and migrates it:
    # removes the npm install, installs pinned deps under <agent dir>/install,
    # puts the launcher in <agent dir>/bin, and offers to update PATH.
    # It has no --yes flag, but every prompt checks for /dev/tty: running it
    # under setsid (no controlling terminal) makes it proceed with the default
    # action non-interactively — no "choose an action" or "start pi now?".
    # Node is ensured in phase_prerequisites() first, so the installer's own
    # /dev/tty-gated Node fallback is never reached under setsid.
    if pi_binary:
        log(f"pi at {pi_binary} is not a managed installation — migrating...")
    else:
        log("pi not found, installing via managed installer...")

    installer = "curl -fsSL https://pi.dev/install.sh | sh"
    if shutil.which("setsid"):
        run_cmd(["setsid", "sh", "-c", installer], use_home_env=True, timeout=600)
    else:
        # No setsid (e.g. macOS): installer stays interactive, default = migrate/install
        log("NOTE: installer will prompt for confirmation — press Enter to accept the default action")
        run_cmd(["sh", "-c", installer], use_home_env=True, timeout=600)

    new_binary = None if args.dry_run else find_pi_binary()
    if new_binary:
        result = run_cmd([str(new_binary), "--version"], capture=True, check=False, use_home_env=True)
        log(f"pi (managed): {result.stdout.strip()} at {new_binary}")
        # PATH persistence is handled by phase_ensure_path() — the setsid
        # wrapper suppresses the upstream installer's PATH prompt, so
        # relying on it (or on a warning) leaves fresh installs without pi.
    else:
        log("WARNING: installer finished but pi not found — check ~/.pi/agent/bin")


# ---------------------------------------------------------------------------
# PATH persistence
#
# The managed installer puts the launcher in <agent dir>/bin/pi and records
# ~/.local/bin/pi as its entrypoint, but its "add to PATH" prompt is gated
# on /dev/tty and therefore never fires under the setsid wrapper above.
# install.py must therefore persist PATH itself, otherwise `pi` is not
# runnable from a fresh shell after a fresh install.
# ---------------------------------------------------------------------------

def _path_guard_block(bin_dir: Path) -> str:
    """Guarded, prepend-only PATH block for a profile.

    A plain `export PATH=...:$PATH` duplicates the entry every time the
    profile is sourced (e.g. nested shells). The `case` guard makes
    re-sourcing a no-op: the dir is added only when no PATH element
    already matches it (start, middle, or end, with or without a
    trailing colon).
    """
    d = str(bin_dir)
    return (
        "case $PATH in\n"
        f"    *{d}*) ;;\n"
        f"    {d}*) ;;\n"
        f"    *{d}) ;;\n"
        f"    *{d}:) ;;\n"
        f"    *) PATH={d}:${{PATH}};;\n"
        "esac"
    )


def _dir_already_in_profile(existing: str, bin_dir: Path) -> bool:
    """True if a guard block (ours or hand-written) or export covers bin_dir."""
    d = str(bin_dir)
    return f"*{d}*)" in existing or f'export PATH="{d}:' in existing or f"PATH={d}:" in existing


def _ensure_profile_paths(profile: Path, bin_dirs: list[Path]) -> None:
    """Idempotently append missing guarded PATH blocks to a shell profile."""
    existing = profile.read_text() if profile.exists() else ""
    missing = [d for d in bin_dirs if not _dir_already_in_profile(existing, d)]
    if not missing:
        return
    if args.dry_run:
        log(f"DRY-RUN: would append PATH guard blocks to {profile}: {[str(d) for d in missing]}")
        return
    try:
        profile.parent.mkdir(parents=True, exist_ok=True)
        with open(profile, "a") as f:
            if existing and not existing.endswith("\n"):
                f.write("\n")
            if "# pi-setup: PATH" not in existing:
                f.write("\n# pi-setup: PATH\n")
            for d in missing:
                f.write(_path_guard_block(d) + "\n")
        log(f"Added PATH guard blocks to {profile}: {[str(d) for d in missing]}")
    except OSError as e:
        error(f"Cannot update {profile}: {e}")


def _ensure_pi_symlink() -> None:
    """Ensure ~/.local/bin/pi -> <agent dir>/bin/pi (managed entrypoint)."""
    target = AGENT_DIR / "bin" / "pi"
    link = HOME / ".local" / "bin" / "pi"
    if not target.exists():
        return
    if link.is_symlink() and link.resolve() == target.resolve():
        return
    if args.dry_run:
        log(f"DRY-RUN: would symlink {link} -> {target}")
        return
    if link.exists() and not link.is_symlink():
        log(f"WARNING: {link} is a regular file — leaving it, use {target} directly")
        return
    try:
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink():
            link.unlink()
        link.symlink_to(target)
        log(f"Symlinked {link} -> {target}")
    except OSError as e:
        error(f"Cannot create symlink {link}: {e}")


def phase_ensure_path() -> None:
    """Persist PATH for pi in shell profiles: only ~/.local/bin.

    pi is reached via the ~/.local/bin/pi symlink (which also covers
    pipx binaries). ~/.pi/agent/bin is redundant once the symlink
    exists, and a standalone Node bin is handled by the pi launcher
    itself (it prepends pi-node/current/bin for its shebang and child
    processes), so neither needs a profile block.
    """
    log("=== Phase: Ensure PATH ===")
    bin_dir = HOME / ".local" / "bin"
    _ensure_pi_symlink()
    _prepend_path(bin_dir)  # current process only; profiles persist it
    profiles = [HOME / ".bashrc", HOME / ".profile"]
    zshrc = HOME / ".zshrc"
    if zshrc.exists() or "zsh" in os.environ.get("SHELL", ""):
        profiles.append(zshrc)
    for profile in profiles:
        _ensure_profile_paths(profile, [bin_dir])


def phase_update_pi() -> None:
    """Update pi and extensions."""
    log("=== Phase: Update Pi ===")

    pi_binary = find_pi_binary()
    if not pi_binary:
        log("pi not found, skipping update")
        return

    log("Updating pi...")
    run_cmd([str(pi_binary), "update"], check=False, use_home_env=True)

    log("Updating extensions...")
    # pi update --extensions can take several minutes for git packages
    run_cmd([str(pi_binary), "update", "--extensions"], check=False, use_home_env=True, timeout=600)


def phase_install_memorywiki() -> None:
    """Install MemoryWiki via pipx."""
    log("=== Phase: Install MemoryWiki ===")

    if args.skip_pipx:
        log("Skipping MemoryWiki (--skip-pipx)")
        # Still create memory directories (needed for config)
        for d in ["project", "global"]:
            mem_dir = HOME / ".agent_memory" / d
            mem_dir.mkdir(parents=True, exist_ok=True)
            log(f"Created {mem_dir}")
        return

    # Check if already installed
    result = run_cmd(["pipx", "list"], capture=True, check=False, use_home_env=True)
    if "memorywiki" in (result.stdout or ""):
        log("MemoryWiki already installed")
    else:
        log("Installing MemoryWiki...")
        run_cmd([
            "pipx", "install", "--force",
            "memorywiki[mcp] @ git+https://github.com/MemoryWiki/MemoryWiki.git@main"
        ], use_home_env=True)

    # Create memory directories
    for d in ["project", "global"]:
        mem_dir = HOME / ".agent_memory" / d
        mem_dir.mkdir(parents=True, exist_ok=True)
        log(f"Created {mem_dir}")


def phase_uninstall_packages() -> None:
    """Uninstall deprecated packages."""
    log("=== Phase: Uninstall Deprecated Packages ===")

    installed = get_installed_packages()
    pi_binary = find_pi_binary()
    if not pi_binary:
        error("pi not found, cannot uninstall packages")
        return

    for pkg in UNINSTALL_PACKAGES:
        if pkg in installed:
            log(f"Uninstalling {pkg}...")
            # pi uninstall can take 7+ minutes, give it 15 min
            run_cmd([str(pi_binary), "uninstall", pkg], check=False, use_home_env=True, timeout=900)
        else:
            log(f"Skipping {pkg} (not installed)")

    # Verify uninstalls actually completed
    still_installed = [p for p in UNINSTALL_PACKAGES if p in get_installed_packages()]
    if still_installed:
        log(f"WARNING: these packages could not be uninstalled: {still_installed}")

    # Also remove from settings.json if still listed
    settings = read_settings()
    packages = settings.get("packages", [])
    normalized_installed = []
    for p in packages:
        source = p.get("source", str(p)) if isinstance(p, dict) else str(p)
        if source not in UNINSTALL_PACKAGES:
            normalized_installed.append(p)

    if len(normalized_installed) != len(packages):
        settings["packages"] = normalized_installed
        write_settings(settings)
        log("Cleaned packages array in settings.json")


def phase_install_packages() -> None:
    """Install current packages in order."""
    log("=== Phase: Install Packages ===")

    pi_binary = find_pi_binary()
    if not pi_binary:
        error("pi not found, cannot install packages")
        return

    settings = read_settings()
    current_packages = get_installed_packages()

    for pkg in INSTALL_PACKAGES:
        if pkg in current_packages:
            log(f"Skipping {pkg} (already installed)")
        else:
            log(f"Installing {pkg}...")
            # pi install can take several minutes for git packages
            run_cmd([str(pi_binary), "install", pkg], check=False, use_home_env=True, timeout=900)

    # Verify installs actually completed
    missing = [p for p in INSTALL_PACKAGES if p not in get_installed_packages()]
    if missing:
        log(f"WARNING: these packages could not be installed: {missing}")

    # Ensure correct order in settings.json
    settings = read_settings()
    packages = settings.get("packages", [])

    # Build ordered list: INSTALL_PACKAGES first, then any extras
    ordered = []
    seen = set()
    for pkg in INSTALL_PACKAGES:
        for p in packages:
            source = p.get("source", str(p)) if isinstance(p, dict) else str(p)
            if source == pkg and pkg not in seen:
                ordered.append(p)
                seen.add(pkg)
                break

    # Add any packages not in INSTALL_PACKAGES (preserve them)
    for p in packages:
        source = p.get("source", str(p)) if isinstance(p, dict) else str(p)
        if source not in seen:
            ordered.append(p)
            seen.add(source)

    if ordered != packages:
        settings["packages"] = ordered
        write_settings(settings)
        log("Reordered packages in settings.json")


LLAMA_SERVER = "http://192.168.8.98/llama"

def phase_llama_server() -> None:
    """Download models.json, certificate, and configure .bashrc for llama server.

    Skips gracefully if the server is unreachable.
    """
    log("=== Phase: Llama Server Setup ===")

    import urllib.request

    # Test if server is reachable
    try:
        urllib.request.urlopen(LLAMA_SERVER, timeout=5)  # nosec B310 - fixed http:// LAN constant
    except Exception:
        log(f"Llama server {LLAMA_SERVER} unreachable, skipping")
        return

    log(f"Llama server {LLAMA_SERVER} reachable")

    # --- Download models.json ---
    models_json = AGENT_DIR / "models.json"
    if models_json.exists():
        log("models.json already exists, skipping download")
    else:
        try:
            url = f"{LLAMA_SERVER}/models.json"
            log(f"Downloading {url}...")
            run_cmd(["curl", "-fsSL", url, "-o", str(models_json)], check=False)
            log(f"Downloaded models.json ({models_json.stat().st_size} bytes)")
        except Exception as e:
            log(f"Failed to download models.json: {e}")

    # --- Download certificate ---
    cert_dir = HOME / "cert"
    cert_file = cert_dir / "llama-server.crt"
    if cert_file.exists():
        log("Certificate already exists, skipping download")
    else:
        try:
            cert_dir.mkdir(parents=True, exist_ok=True)
            url = f"{LLAMA_SERVER}/llama-server.crt"
            log(f"Downloading {url}...")
            run_cmd(["curl", "-fsSL", url, "-o", str(cert_file)], check=False)
            log(f"Downloaded certificate ({cert_file.stat().st_size} bytes)")
        except Exception as e:
            log(f"Failed to download certificate: {e}")

    # --- Configure NODE_EXTRA_CA_CERTS in .bashrc ---
    bashrc = HOME / ".bashrc"
    ca_certs_line = 'export NODE_EXTRA_CA_CERTS="$HOME/cert/llama-server.crt"'

    if bashrc.exists():
        content = bashrc.read_text()
        if "NODE_EXTRA_CA_CERTS" in content and "llama-server.crt" in content:
            log("NODE_EXTRA_CA_CERTS already configured in .bashrc")
        else:
            if args.dry_run:
                log(f"[DRY-RUN] Would append to {bashrc}: {ca_certs_line}")
            else:
                bashrc.write_text(content + "\n" + ca_certs_line + "\n")
                log("Added NODE_EXTRA_CA_CERTS to .bashrc")
    else:
        if args.dry_run:
            log(f"[DRY-RUN] Would create {bashrc} with: {ca_certs_line}")
        else:
            bashrc.write_text(ca_certs_line + "\n")
            log("Created .bashrc with NODE_EXTRA_CA_CERTS")


def phase_config_files() -> None:
    """Create/update configuration files."""
    log("=== Phase: Configuration Files ===")

    # --- settings.json ---
    settings = read_settings()
    needs_update = False

    if args.config_only:
        # In config-only mode, create a full settings.json from scratch
        # (test HOME has no existing settings.json)
        settings["compaction"] = {
            "enabled": True,
            "reserveTokens": 7000,
            "keepRecentTokens": 20000,
        }
        settings["httpIdleTimeoutMs"] = 600000
        settings["packages"] = [
            {"source": pkg} if isinstance(pkg, str) else pkg
            for pkg in INSTALL_PACKAGES
        ]
        needs_update = True
    else:
        # Patch existing settings.json
        compaction = settings.get("compaction", {})

        if not compaction.get("enabled"):
            compaction["enabled"] = True
            needs_update = True
        if compaction.get("reserveTokens") != 7000:
            compaction["reserveTokens"] = 7000
            needs_update = True
        if compaction.get("keepRecentTokens") != 20000:
            compaction["keepRecentTokens"] = 20000
            needs_update = True

        # Remove dead modelOverrides
        providers = settings.get("providers", {})
        if isinstance(providers, dict):
            aivo = providers.get("aivo", {})
            if isinstance(aivo, dict) and "modelOverrides" in aivo:
                del aivo["modelOverrides"]
                if not aivo:
                    del providers["aivo"]
                needs_update = True
        if not providers and "providers" in settings:
            del settings["providers"]
            needs_update = True

        # httpIdleTimeoutMs
        if settings.get("httpIdleTimeoutMs") != 600000:
            settings["httpIdleTimeoutMs"] = 600000
            needs_update = True

        settings["compaction"] = compaction

    if needs_update:
        write_settings(settings)

    # --- pi-blackhole-config.json ---
    blackhole_path = AGENT_DIR / "pi-blackhole" / "pi-blackhole-config.json"
    blackhole_config = {
        "compaction": "auto",
        "compactionEngine": "blackhole",
        "tailBehavior": "pi-default",
        "midRunCompaction": "resume",
        "compactAfterTokens": 999999,
        "memory": True,
        "observeAfterTokens": 15000,
        "reflectAfterTokens": 25000,
        "dropperPressureThreshold": 0.70,
        "agentMaxTurns": 16,
        "observationsPoolMaxTokens": 20000,
        "observationsPoolTargetTokens": 10000,
        "reflectorInputMaxTokens": 80000,
        "dropperInputMaxTokens": 80000,
        "observerChunkMaxTokens": 40000,
        "debug": False,
        "debugLog": False,
    }
    write_json(blackhole_path, blackhole_config)

    # --- loop-police.json ---
    loop_police_path = AGENT_DIR / "git" / "github.com" / "tavasti" / "pi-loop-police" / "extensions" / "loop-police.json"
    loop_police_config = {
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
        "TOOL_LOOP_BAN": 0,
    }
    write_json(loop_police_path, loop_police_config)

    # --- web-search.json ---
    web_search_path = PI_DIR / "web-search.json"
    write_json(web_search_path, {"workflow": "none"})

    # --- mcp.json ---
    mcp_path = AGENT_DIR / "mcp.json"
    pipx_python = find_pipx_python()
    pipx_site_packages = find_pipx_site_packages()

    if args.config_only and not pipx_python:
        # In config-only mode, use placeholder paths — real paths set after pipx install
        pipx_python = HOME / ".local" / "share" / "pipx" / "venvs" / "memorywiki" / "bin" / "python"
        pipx_site_packages = None
        log(f"Using placeholder pipx python: {pipx_python}")

    # Built-in pi MCP extension (builtin:mcp) reads this file. Format notes:
    #  - stdio is inferred from `command`; no `transport`/`settings`/`lifecycle` fields
    #  - `timeout` is in seconds
    #  - servers connect in the background at session start (eager equivalent)
    #  - tools are registered as mcp__<server>__<tool>, e.g. mcp__memorywiki_memory__memorywiki_recall
    mcp_config = {
        "mcpServers": {
            "memorywiki-memory": {
                "command": str(pipx_python),
                "args": ["-m", "memorywiki_mcp", "--transport", "stdio"],
                "timeout": 30,
                "description": "Long-term cross-session memory (MemoryWiki): hybrid recall, session summaries, crystallized semantic/procedural knowledge.",
                "env": {
                    "PYTHONPATH": str(pipx_site_packages) if pipx_site_packages else "",
                    "MEMORY_BACKEND": "local",
                    "MEMORY_PROJECT_ROOT": str(HOME / ".agent_memory" / "project"),
                    "MEMORY_GLOBAL_ROOT": str(HOME / ".agent_memory" / "global"),
                    "MEMORY_TIMEZONE": "UTC",
                    "MEMORY_MCP_WRITE_ENABLED": "true",
                    "MEMORY_GLOBAL_WRITE_ENABLED": "true",
                },
            }
        },
    }
    write_json(mcp_path, mcp_config)


def phase_extensions() -> None:
    """Copy custom extensions."""
    log("=== Phase: Extensions ===")

    script_dir = Path(__file__).parent.resolve()
    extensions_dir = AGENT_DIR / "extensions"
    extensions_dir.mkdir(parents=True, exist_ok=True)

    # --- permission-gate.ts ---
    # Always update from script dir (has newer changes like RPC mode check)
    permission_gate = extensions_dir / "permission-gate.ts"
    pg_src = script_dir / "permission-gate.ts"
    if pg_src.exists():
        shutil.copy2(pg_src, permission_gate)
        log(f"Updated permission-gate.ts from {pg_src}")
    else:
        # Fallback: find in npm global modules
        result = run_cmd(
            [
                "find",
                str(HOME / ".local" / "lib" / "node_modules" / "@earendil-works" / "pi-coding-agent" / "examples" / "extensions"),
                "-name", "permission-gate.ts",
            ],
            capture=True,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            src = Path(result.stdout.strip().split("\n")[0])
            if src.exists():
                shutil.copy2(src, permission_gate)
                log(f"Copied permission-gate.ts from {src}")
            else:
                log("permission-gate.ts not found in npm examples")
        else:
            log("permission-gate.ts not found — skipping")

    # --- handoff.ts ---
    handoff_src = script_dir / "handoff.ts"
    handoff_dst = extensions_dir / "handoff.ts"
    if handoff_src.exists():
        shutil.copy2(handoff_src, handoff_dst)
        log(f"Copied handoff.ts from {handoff_src}")
    else:
        log("handoff.ts not found in script directory — skipping")


def phase_cleanup() -> None:
    """Remove deprecated files and directories."""
    log("=== Phase: Cleanup ===")

    for path in get_remove_files():
        if path.exists():
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                    log(f"Removed directory: {path}")
                else:
                    path.unlink()
                    log(f"Removed file: {path}")
            except OSError as e:
                log(f"Cannot remove {path}: {e}")
        else:
            log(f"Skipping {path} (not found)")

    # Remove engram via brew if on macOS
    if shutil.which("brew"):
        run_cmd(["brew", "uninstall", "gentleman-programming/tap/engram"], check=False)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    global args
    parser = argparse.ArgumentParser(description="Pi Setup — Full Bootstrap Installer")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done")
    parser.add_argument("--skip-pi", action="store_true", help="Skip pi installation")
    parser.add_argument("--skip-pipx", action="store_true", help="Skip pipx/MemoryWiki installation")
    parser.add_argument("--install-node-standalone", action="store_true",
                        help="If Node is missing/too old, install standalone Node 22.x without prompting")
    parser.add_argument("--home", default=None, help="Override $HOME for pi paths (test mode)")
    parser.add_argument("--config-only", action="store_true",
                        help="Only create config files and extensions (skip system-level phases)")
    args = parser.parse_args()

    _resolve_paths(args.home)

    log(f"Home: {HOME}")
    log(f"Agent dir: {AGENT_DIR}")
    log(f"Pi dir: {PI_DIR}")

    if args.config_only:
        log("CONFIG-ONLY MODE — skipping system-level phases")
        phase_config_files()
        phase_extensions()
        log("=== Config installation complete ===")
        return

    phase_prerequisites()
    phase_install_pi()
    phase_ensure_path()
    phase_update_pi()
    phase_install_memorywiki()
    phase_uninstall_packages()
    phase_install_packages()
    phase_llama_server()
    phase_config_files()
    phase_extensions()
    phase_cleanup()

    log("=== Installation complete ===")
    log("Run 'python3 verify.py' to verify the installation.")


if __name__ == "__main__":
    main()
