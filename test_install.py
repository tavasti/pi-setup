#!/usr/bin/env python3
"""
Pi Setup — Integration Test for install.py + verify.py

Two modes:
  --config-only  (default, fast) — tests config file generation only
  --full         (slow, needs network) — full install with pi packages

Config-only catches: hardcoded paths, JSON errors, missing mkdir, extension copies.
Full install catches: pi package installation, settings.json merging, package ordering.

Usage:
  python3 test_install.py                # config-only test (fast)
  python3 test_install.py --full         # full install test (slow, needs network)
  python3 test_install.py --keep         # keep temp dir for inspection
  python3 test_install.py --verbose      # show install/verify output
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).parent.resolve()
INSTALL_SCRIPT = SCRIPT_DIR / "install.py"
VERIFY_SCRIPT = SCRIPT_DIR / "verify.py"

# Config files that install.py should create
EXPECTED_CONFIG_FILES = [
    ".pi/web-search.json",
    ".pi/agent/settings.json",
    ".pi/agent/mcp.json",
    ".pi/agent/pi-blackhole/pi-blackhole-config.json",
    ".pi/agent/git/github.com/tavasti/pi-loop-police/extensions/loop-police.json",
    ".pi/agent/extensions/handoff.ts",
    ".pi/agent/extensions/permission-gate.ts",
]

# Settings.json keys that must have correct values
EXPECTED_SETTINGS = {
    "compaction.enabled": True,
    "compaction.reserveTokens": 15000,
    "compaction.keepRecentTokens": 20000,
    "httpIdleTimeoutMs": 600000,
}

# Blackhole config keys that must have correct values
EXPECTED_BLACKHOLE = {
    "compactAfterTokens": 999999,
    "compactionEngine": "blackhole",
    "memory": True,
    "debugLog": False,
    "dropperPressureThreshold": 0.70,
}


def log(msg: str) -> None:
    print(f"[test] {msg}")


def error(msg: str) -> None:
    print(f"[ERROR] {msg}", file=sys.stderr)


def get_nested(d: dict, key_path: str):
    keys = key_path.split(".")
    val = d
    for k in keys:
        if isinstance(val, dict):
            val = val.get(k)
        else:
            return None
    return val


def run_step(cmd: list[str], label: str, verbose: bool, timeout: int = 600) -> subprocess.CompletedProcess:
    log(f"Running: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if verbose:
        print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
    return result


def validate_configs(test_home: Path, verbose: bool) -> tuple[int, int]:
    """Validate config files, settings.json, blackhole config."""
    passed = 0
    failed = 0

    # ---------------------------------------------------------------
    # Check expected files exist
    # ---------------------------------------------------------------
    log("Checking expected files")

    for rel_path in EXPECTED_CONFIG_FILES:
        full_path = test_home / rel_path
        if full_path.exists():
            if verbose:
                log(f"  [OK] {rel_path}")
            passed += 1
        else:
            error(f"  [MISSING] {rel_path}")
            failed += 1

    # ---------------------------------------------------------------
    # Validate settings.json values
    # ---------------------------------------------------------------
    log("Validating settings.json values")

    settings_path = test_home / ".pi" / "agent" / "settings.json"
    if settings_path.exists():
        with open(settings_path) as f:
            settings = json.load(f)

        for key_path, expected_val in EXPECTED_SETTINGS.items():
            actual = get_nested(settings, key_path)
            if actual == expected_val:
                if verbose:
                    log(f"  [OK] {key_path} = {actual}")
                passed += 1
            else:
                error(f"  [FAIL] {key_path}: expected {expected_val}, got {actual}")
                failed += 1

        # Check packages array
        packages = settings.get("packages", [])
        if len(packages) >= 14:
            if verbose:
                log(f"  [OK] packages count = {len(packages)}")
            passed += 1
        else:
            error(f"  [FAIL] packages count = {len(packages)}, expected >= 14")
            failed += 1

        # Check pi-ai is first
        if packages:
            first_source = (
                packages[0].get("source", str(packages[0]))
                if isinstance(packages[0], dict)
                else str(packages[0])
            )
            if first_source == "npm:@earendil-works/pi-ai":
                if verbose:
                    log(f"  [OK] pi-ai is first")
                passed += 1
            else:
                error(f"  [FAIL] first package is {first_source}")
                failed += 1

        # Check no modelOverrides
        providers = settings.get("providers", {})
        aivo = providers.get("aivo", {}) if isinstance(providers, dict) else {}
        if isinstance(aivo, dict) and "modelOverrides" in aivo:
            error(f"  [FAIL] modelOverrides still present")
            failed += 1
        else:
            if verbose:
                log(f"  [OK] no modelOverrides")
            passed += 1
    else:
        error("  settings.json not found")
        failed += len(EXPECTED_SETTINGS) + 3

    # ---------------------------------------------------------------
    # Validate blackhole config values
    # ---------------------------------------------------------------
    log("Validating pi-blackhole-config.json values")

    blackhole_path = test_home / ".pi" / "agent" / "pi-blackhole" / "pi-blackhole-config.json"
    if blackhole_path.exists():
        with open(blackhole_path) as f:
            blackhole = json.load(f)

        for key, expected_val in EXPECTED_BLACKHOLE.items():
            actual = blackhole.get(key)
            if actual == expected_val:
                if verbose:
                    log(f"  [OK] {key} = {actual}")
                passed += 1
            else:
                error(f"  [FAIL] {key}: expected {expected_val}, got {actual}")
                failed += 1
    else:
        error("  pi-blackhole-config.json not found")
        failed += len(EXPECTED_BLACKHOLE)

    return passed, failed


def main() -> None:
    parser = argparse.ArgumentParser(description="Pi Setup — Integration Test")
    parser.add_argument(
        "--full",
        action="store_true",
        help="Full install with pi packages (slow, needs network)",
    )
    parser.add_argument("--keep", action="store_true", help="Keep temp dir after test")
    parser.add_argument("--verbose", action="store_true", help="Show install/verify output")
    args = parser.parse_args()

    total_passed = 0
    total_failed = 0

    # Create temp HOME
    tmpdir = tempfile.mkdtemp(prefix="pi-test-")
    test_home = Path(tmpdir)
    log(f"Test HOME: {test_home}")

    try:
        # ---------------------------------------------------------------
        # Step 1: Run install.py
        # ---------------------------------------------------------------
        if args.full:
            log("Step 1: Running install.py --home <tmp> --skip-pipx (FULL install)")
            log("  NOTE: --skip-pipx skips MemoryWiki (pipx unreliable in test env)")
            log("  This installs pi packages and config files — may take several minutes")
            cmd = [
                sys.executable,
                str(INSTALL_SCRIPT),
                "--home", str(test_home),
                "--skip-pipx",
            ]
            result = run_step(cmd, "install.py --full", args.verbose, timeout=600)
        else:
            log("Step 1: Running install.py --config-only --home <tmp>")
            cmd = [
                sys.executable,
                str(INSTALL_SCRIPT),
                "--config-only",
                "--home", str(test_home),
            ]
            result = run_step(cmd, "install.py --config-only", args.verbose)

        if result.returncode != 0:
            error(f"install.py failed (exit {result.returncode})")
            total_failed += 1
        else:
            total_passed += 1
            log("  install.py succeeded")

        # ---------------------------------------------------------------
        # Step 2: Validate config files
        # ---------------------------------------------------------------
        log("Step 2: Validating config files")
        p, f = validate_configs(test_home, args.verbose)
        total_passed += p
        total_failed += f

        # ---------------------------------------------------------------
        # Step 3: Run verify.py
        # ---------------------------------------------------------------
        if args.full:
            log("Step 3: Running verify.py --home <tmp>")
            cmd = [
                sys.executable,
                str(VERIFY_SCRIPT),
                "--home", str(test_home),
            ]
        else:
            log("Step 3: Running verify.py --no-pi --home <tmp>")
            cmd = [
                sys.executable,
                str(VERIFY_SCRIPT),
                "--no-pi",
                "--home", str(test_home),
            ]
        result = run_step(cmd, "verify.py", args.verbose)

        if result.returncode == 0:
            log("  verify.py passed")
            total_passed += 1
        else:
            error(f"  verify.py failed (exit {result.returncode})")
            for line in result.stdout.split("\n"):
                if "[FAIL]" in line:
                    error(f"    {line.strip()}")
            total_failed += 1

        # ---------------------------------------------------------------
        # Step 4 (full mode): Try running pi
        # ---------------------------------------------------------------
        if args.full:
            log("Step 4: Testing pi binary with test HOME")
            pi_path = shutil.which("pi")
            if pi_path:
                system_path = subprocess.run(["printenv", "PATH"], capture_output=True, text=True).stdout.strip()
                pi_dir = Path(pi_path).parent.as_posix()
                env = {"HOME": str(test_home), "PATH": pi_dir + ":" + system_path}
                result = subprocess.run(
                    [pi_path, "--version"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    env=env,
                )
                if result.returncode == 0:
                    log(f"  pi --version: {result.stdout.strip()}")
                    total_passed += 1
                else:
                    error(f"  pi --version failed: {result.stderr.strip()}")
                    total_failed += 1
            else:
                error("  pi binary not found in PATH")
                total_failed += 1

        # ---------------------------------------------------------------
        # Summary
        # ---------------------------------------------------------------
        total = total_passed + total_failed
        print(f"\n{'=' * 50}")
        mode = "FULL" if args.full else "CONFIG-ONLY"
        print(f"Integration Test Results ({mode}): {total_passed}/{total} passed, {total_failed} failed")

        if total_failed > 0:
            print(f"\nOVERALL: FAIL")
        else:
            print(f"\nOVERALL: PASS")

        if args.keep:
            log(f"Temp dir preserved: {test_home}")
        else:
            log("Cleaning up temp dir")
            shutil.rmtree(test_home, ignore_errors=True)

        sys.exit(1 if total_failed > 0 else 0)

    except subprocess.TimeoutExpired as e:
        error(f"Test timed out: {e.cmd}")
        if args.keep:
            log(f"Temp dir preserved: {test_home}")
        else:
            shutil.rmtree(test_home, ignore_errors=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
