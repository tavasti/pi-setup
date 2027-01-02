"""Tests for install.py PATH persistence (phase_ensure_path)."""

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

_spec = importlib.util.spec_from_file_location("install", Path(__file__).parent / "install.py")
assert _spec and _spec.loader
install: Any = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(install)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("SHELL", "/bin/bash")
    install.HOME = tmp_path
    install.AGENT_DIR = tmp_path / ".pi" / "agent"
    install.PI_DIR = tmp_path / ".pi"
    install.args = SimpleNamespace(dry_run=False)
    return tmp_path


def _make_pi(home):
    pi = home / ".pi" / "agent" / "bin" / "pi"
    pi.parent.mkdir(parents=True)
    pi.write_text("#!/bin/sh\n")
    return pi


def _expected_block(d: Path) -> str:
    return install._path_guard_block(d)


def test_profile_paths_idempotent(home):
    dirs = [home / ".pi" / "agent" / "bin", home / ".local" / "bin"]
    install._ensure_profile_paths(home / ".bashrc", dirs)
    first = (home / ".bashrc").read_text()
    install._ensure_profile_paths(home / ".bashrc", dirs)
    assert (home / ".bashrc").read_text() == first
    for d in dirs:
        assert _expected_block(d) in first
        assert first.count(f"PATH={d}:${{PATH}}") == 1
    assert "export PATH=" not in first


def test_profile_paths_preserves_existing_content(home):
    (home / ".bashrc").write_text("alias ll='ls -l'\n")
    install._ensure_profile_paths(home / ".bashrc", [home / ".local" / "bin"])
    content = (home / ".bashrc").read_text()
    assert content.startswith("alias ll='ls -l'\n")
    assert content.count(_expected_block(home / ".local" / "bin")) == 1


def test_existing_handwritten_guard_not_duplicated(home):
    d = home / ".local" / "bin"
    (home / ".bashrc").write_text(_expected_block(d) + "\n")
    install._ensure_profile_paths(home / ".bashrc", [d, home / ".pi" / "agent" / "bin"])
    content = (home / ".bashrc").read_text()
    assert content.count(_expected_block(d)) == 1
    assert _expected_block(home / ".pi" / "agent" / "bin") in content


def test_guard_block_is_shell_idempotent(home):
    import subprocess

    d = home / ".local" / "bin"
    profile = home / "guard.sh"
    profile.write_text(_expected_block(d) + "\n")
    result = subprocess.run(
        ["bash", "-c", f"PATH=/usr/bin:/bin; source {profile}; source {profile}; printf '%s' \"$PATH\""],
        capture_output=True, text=True, check=True,
    )
    assert result.stdout.split(":") == [str(d), "/usr/bin", "/bin"]


def test_pi_symlink_created_and_kept(home):
    target = _make_pi(home)
    install._ensure_pi_symlink()
    link = home / ".local" / "bin" / "pi"
    assert link.is_symlink() and link.resolve() == target.resolve()
    install._ensure_pi_symlink()  # second run: no error, same link
    assert link.is_symlink()


def test_phase_ensure_path_writes_profiles(home, monkeypatch):
    _make_pi(home)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    install.phase_ensure_path()
    for profile in (".bashrc", ".profile"):
        content = (home / profile).read_text()
        assert _expected_block(home / ".local" / "bin") in content
        # Only ~/.local/bin: ~/.pi/agent/bin is covered by the symlink,
        # standalone Node by the pi launcher itself.
        assert _expected_block(home / ".pi" / "agent" / "bin") not in content
        assert "pi-node" not in content
        assert "export PATH=" not in content
    assert str(home / ".local" / "bin") in os.environ["PATH"].split(os.pathsep)
    assert (home / ".local" / "bin" / "pi").is_symlink()
