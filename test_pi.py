#!/usr/bin/env python3
"""
Pi installation test script.

Spawns `pi --mode rpc`, sets a model, runs a battery of tests,
and reports pass/fail for each.

Tests verify:
  1. RPC connection works
  2. Model loads (aivo/Qwen3.6-27B-Q8-default)
  3. Basic chat response (no tools)
  4. Tool call: bash
  5. Tool call: read
  6. Tool call: write + read (round-trip)
  7. Multi-step task (goal: create a file with specific content)

Usage:
  python3 test_pi.py

Requires: pi installed and accessible on PATH.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import threading
import queue
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


def log(msg: str = ""):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}")


# ── Configuration ────────────────────────────────────────────────────────────

PROVIDER = "aivo"
MODEL_ID = "Qwen3.6-27B-Q8-default"

# Working directory — pi runs here, tests create temp files here
WORK_DIR = Path(__file__).parent / "test-output"

# How long to wait for model loading
MODEL_LOAD_TIMEOUT = 120.0  # seconds

# How long to wait for each test prompt to complete
PROMPT_TIMEOUT = 120.0  # seconds

# Stall detection within a single turn
STALL_TIMEOUT = 90.0  # seconds


# ── Data structures ─────────────────────────────────────────────────────────

@dataclass
class TestResult:
    name: str
    passed: bool = False
    duration: float = 0.0
    error: str = ""
    details: str = ""


@dataclass
class TestRun:
    start_time: str = ""
    end_time: str = ""
    model_id: str = ""
    tests: list = field(default_factory=list)
    passed: int = 0
    failed: int = 0


# ── Pi RPC client ────────────────────────────────────────────────────────────

class PiRpcClient:
    """Client for pi --mode rpc JSON protocol (from benchmark.py)."""

    def __init__(self, work_dir: Path, session_dir: Path, name: str = "test", config_dir: Optional[Path] = None):
        self.work_dir = work_dir
        self.session_dir = session_dir
        self.name = name
        self.config_dir = config_dir
        self.proc: Optional[subprocess.Popen] = None
        self.output_text = ""
        self.turns = 0
        self.tool_calls = 0
        self.tool_call_details = []  # list of (tool_name, args_summary)
        self.last_activity_time = 0.0
        self.agent_running = False
        self.has_seen_activity = False
        self._request_id = 0
        self._responses: dict = {}
        self._response_lock = threading.Lock()
        self._stdout_thread: Optional[threading.Thread] = None
        self._running = False
        self._events = queue.Queue()

    def _read_stdout(self):
        while self._running and self.proc and self.proc.poll() is None:
            try:
                line = self.proc.stdout.readline()
                if not line:
                    break
                event = self.process_stdout_line(line)
                if event:
                    self._events.put(event)
            except Exception as e:
                log(f"  stdout read error: {e}")
                break

    def start(self):
        cmd = [
            "pi", "--mode", "rpc",
            "--no-session",
            "--name", self.name,
            "-a",
        ]
        env = os.environ.copy()
        # Unset inherited session vars so worker gets its own session
        for key in ("PI_SESSION_FILE", "PI_SESSION_ID", "PI_INTERCOM_SESSION_ID"):
            env.pop(key, None)
        if self.config_dir is not None:
            env["PI_CODING_AGENT_DIR"] = str(self.config_dir)
            log(f"  Using PI_CODING_AGENT_DIR={self.config_dir}")
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(self.work_dir),
            bufsize=1,
            env=env,
        )
        self._running = True
        self._stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self._stdout_thread.start()
        self.last_activity_time = time.time()
        log(f"  Started pi RPC (pid={self.proc.pid})")

    def stop(self):
        self._running = False
        if self.proc:
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=5)
            except Exception as e:
                log(f"  Error stopping: {e}")
            self.proc = None
        if self._stdout_thread and self._stdout_thread.is_alive():
            self._stdout_thread.join(timeout=3)

    def send_command(self, cmd: dict, timeout: float = 30.0) -> dict:
        self._request_id += 1
        cmd["id"] = str(self._request_id)
        line = json.dumps(cmd) + "\n"

        if not self.proc or not self.proc.stdin or self.proc.stdin.closed:
            raise RuntimeError("Process not running")

        self.proc.stdin.write(line)
        self.proc.stdin.flush()
        self.last_activity_time = time.time()

        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._response_lock:
                resp = self._responses.pop(str(self._request_id), None)
            if resp:
                return resp
            time.sleep(0.1)

        raise TimeoutError(f"No response for {cmd.get('type','?')} within {timeout}s")

    def process_stdout_line(self, line: str) -> Optional[dict]:
        line = line.rstrip("\r\n")
        if not line:
            return None
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return None

        if data.get("type") == "response" and "id" in data:
            with self._response_lock:
                self._responses[data["id"]] = data
            return data

        return self._handle_event(data)

    def _handle_event(self, event: dict) -> dict:
        etype = event.get("type", "")
        self.last_activity_time = time.time()

        if etype == "agent_start":
            self.agent_running = True
        elif etype == "agent_end":
            self.agent_running = False
            self.turns += 1
        elif etype == "tool_execution_start":
            self.tool_calls += 1
            self.has_seen_activity = True
            tool_name = event.get("toolName", event.get("name", "unknown"))
            args = event.get("args", event.get("input", {}))
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    pass
            args_summary = json.dumps(args)[:200] if isinstance(args, dict) else str(args)[:200]
            self.tool_call_details.append((tool_name, args_summary))
        elif etype == "message_update":
            ame = event.get("assistantMessageEvent", {})
            if ame.get("type") == "text_delta":
                delta = ame.get("delta", "")
                self.output_text += delta
                self.has_seen_activity = True

        return event

    def set_model(self, provider: str, model_id: str, timeout: float = 120.0) -> dict:
        return self.send_command({
            "type": "set_model",
            "provider": provider,
            "modelId": model_id,
        }, timeout=timeout)

    def send_prompt(self, message: str) -> dict:
        return self.send_command({
            "type": "prompt",
            "message": message,
        })

    def wait_for_turn_end(self, timeout: float = 120.0) -> bool:
        """Wait for the agent to finish its current turn. Returns True if completed."""
        start = time.time()
        while time.time() - start < timeout:
            # Drain events
            while not self._events.empty():
                try:
                    event = self._events.get_nowait()
                except queue.Empty:
                    break

            if not self.agent_running and self.has_seen_activity:
                return True

            if self.proc and self.proc.poll() is not None:
                return False  # Process died

            # Stall check
            if self.has_seen_activity and (time.time() - self.last_activity_time) > STALL_TIMEOUT:
                log(f"  STALL: no activity for {STALL_TIMEOUT}s")
                return False

            time.sleep(0.2)
        return False  # Timeout

    def get_tools_used(self) -> list:
        """Return list of tool names used so far."""
        return [name for name, _ in self.tool_call_details]

    def get_tool_names(self) -> list:
        """Return list of unique tool names used."""
        return list(set(self.get_tools_used()))


# ── Test definitions ─────────────────────────────────────────────────────────

def test_rpc_connection(client: PiRpcClient) -> TestResult:
    """Test 1: RPC connection and model loading."""
    result = TestResult(name="RPC connection + model load")
    start = time.time()
    try:
        resp = client.set_model(PROVIDER, MODEL_ID, timeout=MODEL_LOAD_TIMEOUT)
        if resp.get("success"):
            model_data = resp.get("data", {})
            result.passed = True
            result.details = f"Model: {model_data.get('name', MODEL_ID)}"
        else:
            result.error = f"set_model failed: {resp.get('error', 'unknown')}"
    except Exception as e:
        result.error = str(e)
    result.duration = time.time() - start
    return result


def test_basic_chat(client: PiRpcClient) -> TestResult:
    """Test 2: Basic chat response (no tools needed)."""
    result = TestResult(name="Basic chat response")
    start = time.time()
    try:
        client.output_text = ""
        client.tool_calls = 0
        client.has_seen_activity = False
        client.tool_call_details = []

        client.send_prompt("Reply with exactly: PI_TEST_OK. Nothing else.")
        if client.wait_for_turn_end(PROMPT_TIMEOUT):
            if "PI_TEST_OK" in client.output_text:
                result.passed = True
                result.details = f"Got response in {client.turns} turn(s), {len(client.output_text)} chars"
            else:
                result.error = f"Response did not contain PI_TEST_OK. Got: {client.output_text[:200]}"
        else:
            result.error = "Turn did not complete (timeout or stall)"
    except Exception as e:
        result.error = str(e)
    result.duration = time.time() - start
    return result


def test_bash_tool(client: PiRpcClient) -> TestResult:
    """Test 3: Tool call — bash."""
    result = TestResult(name="Bash tool call")
    start = time.time()
    try:
        client.output_text = ""
        client.tool_calls = 0
        client.has_seen_activity = False
        client.tool_call_details = []

        client.send_prompt("Run this command: echo PI_BASH_TEST_OK. Tell me the output.")
        if client.wait_for_turn_end(PROMPT_TIMEOUT):
            tools = client.get_tool_names()
            if "bash" in tools or "PI_BASH_TEST_OK" in client.output_text:
                result.passed = True
                result.details = f"Tools used: {tools}, turns={client.turns}"
            else:
                result.error = f"No bash tool used. Tools: {tools}. Output: {client.output_text[:200]}"
        else:
            result.error = "Turn did not complete"
    except Exception as e:
        result.error = str(e)
    result.duration = time.time() - start
    return result


def test_read_tool(client: PiRpcClient) -> TestResult:
    """Test 4: Tool call — read a file."""
    result = TestResult(name="Read tool call")
    start = time.time()
    try:
        client.output_text = ""
        client.tool_calls = 0
        client.has_seen_activity = False
        client.tool_call_details = []

        # Create a test file first
        test_file = WORK_DIR / "_test_read.txt"
        test_file.write_text("PI_READ_TEST_CONTENT", encoding="utf-8")

        client.send_prompt(
            f"Read the file {test_file} and tell me what it contains."
        )
        if client.wait_for_turn_end(PROMPT_TIMEOUT):
            tools = client.get_tool_names()
            if "read" in tools or "PI_READ_TEST_CONTENT" in client.output_text:
                result.passed = True
                result.details = f"Tools used: {tools}"
            else:
                result.error = f"No read tool. Tools: {tools}. Output: {client.output_text[:200]}"
        else:
            result.error = "Turn did not complete"
    except Exception as e:
        result.error = str(e)
    result.duration = time.time() - start
    return result


def test_write_and_read(client: PiRpcClient) -> TestResult:
    """Test 5: Tool call — write a file, then read it back."""
    result = TestResult(name="Write + read round-trip")
    start = time.time()
    try:
        client.output_text = ""
        client.tool_calls = 0
        client.has_seen_activity = False
        client.tool_call_details = []

        test_file = WORK_DIR / "_test_write.txt"
        expected_content = "PI_WRITE_TEST_CONTENT_12345"

        client.send_prompt(
            f"Write the text '{expected_content}' to the file {test_file}. "
            f"Then read it back and confirm the content matches."
        )
        if client.wait_for_turn_end(PROMPT_TIMEOUT):
            tools = client.get_tool_names()
            file_exists = test_file.exists()
            file_content = test_file.read_text(encoding="utf-8") if file_exists else ""

            if "write" in tools and file_exists and expected_content in file_content:
                result.passed = True
                result.details = f"Tools: {tools}, file content: {file_content[:100]}"
            else:
                errors = []
                if "write" not in tools:
                    errors.append(f"no write tool (got {tools})")
                if not file_exists:
                    errors.append("file not created")
                if expected_content not in file_content:
                    errors.append(f"content mismatch: got '{file_content[:50]}'")
                result.error = "; ".join(errors)
        else:
            result.error = "Turn did not complete"
    except Exception as e:
        result.error = str(e)
    result.duration = time.time() - start
    return result


def test_multi_step_task(client: PiRpcClient) -> TestResult:
    """Test 6: Multi-step task — create a Python script and verify it runs."""
    result = TestResult(name="Multi-step task (create + run script)")
    start = time.time()
    try:
        client.output_text = ""
        client.tool_calls = 0
        client.has_seen_activity = False
        client.tool_call_details = []

        script_file = WORK_DIR / "_test_script.py"

        client.send_prompt(
            f"Create a Python script at {script_file} that prints 'PI_MULTI_STEP_OK' "
            f"when run. Then run it with python3 and tell me the output."
        )
        if client.wait_for_turn_end(PROMPT_TIMEOUT):
            tools = client.get_tool_names()
            file_exists = script_file.exists()

            if file_exists:
                # Actually run the script to verify
                proc = subprocess.run(
                    ["python3", str(script_file)],
                    capture_output=True, text=True, timeout=10
                )
                if "PI_MULTI_STEP_OK" in proc.stdout:
                    result.passed = True
                    result.details = (
                        f"Tools: {tools}, script runs OK, "
                        f"stdout: {proc.stdout.strip()}"
                    )
                else:
                    result.error = (
                        f"Script exists but output wrong. "
                        f"stdout: {proc.stdout[:100]}, stderr: {proc.stderr[:100]}"
                    )
            else:
                result.error = f"Script not created. Tools: {tools}"
        else:
            result.error = "Turn did not complete"
    except Exception as e:
        result.error = str(e)
    result.duration = time.time() - start
    return result


def test_memory_tools(client: PiRpcClient) -> TestResult:
    """Test 7: Verify memory tools are available."""
    result = TestResult(name="Memory tools available")
    start = time.time()
    try:
        client.output_text = ""
        client.tool_calls = 0
        client.has_seen_activity = False
        client.tool_call_details = []

        client.send_prompt(
            "Use the memory_status tool to check the memory system health. "
            "Tell me what it reports."
        )
        if client.wait_for_turn_end(PROMPT_TIMEOUT):
            tools = client.get_tool_names()
            # Memory tools include: memory_status, memory_write, memory_read, etc.
            memory_tools = [t for t in tools if "memory" in t.lower()]
            if memory_tools or "memory" in client.output_text.lower():
                result.passed = True
                result.details = f"Memory tools used: {memory_tools}"
            else:
                # Might just list tools without calling — check output
                if "memory_status" in client.output_text or "memory" in client.output_text.lower():
                    result.passed = True
                    result.details = "Memory mentioned in response"
                else:
                    result.error = f"No memory tool interaction. Tools: {tools}. Output: {client.output_text[:200]}"
        else:
            result.error = "Turn did not complete"
    except Exception as e:
        result.error = str(e)
    result.duration = time.time() - start
    return result


# ── Main runner ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Pi installation test")
    parser.add_argument("--config-dir", type=Path, default=None,
                        help="PI_CODING_AGENT_DIR to use (isolated config)")
    args = parser.parse_args()

    log("Pi Installation Test")
    log(f"Model: {PROVIDER}/{MODEL_ID}")
    log(f"Work dir: {WORK_DIR}")
    if args.config_dir:
        log(f"Config dir: {args.config_dir}")
    log()

    # Setup
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if args.config_dir:
        session_dir = args.config_dir / "sessions"
    else:
        session_dir = WORK_DIR / "session"
    session_dir.mkdir(parents=True, exist_ok=True)

    run = TestRun(
        start_time=datetime.now(timezone.utc).isoformat(),
        model_id=MODEL_ID,
    )

    client = PiRpcClient(
        work_dir=WORK_DIR,
        session_dir=session_dir,
        name="pi-test",
        config_dir=args.config_dir,
    )

    # Tests to run (in order)
    tests = [
        test_rpc_connection,
        test_basic_chat,
        test_bash_tool,
        test_read_tool,
        test_write_and_read,
        test_multi_step_task,
        test_memory_tools,
    ]

    try:
        client.start()
        time.sleep(5)  # Wait for pi to initialize

        for i, test_fn in enumerate(tests, 1):
            test_name = (test_fn.__doc__ or "").strip().split(chr(10))[0]
            log(f"\nTest {i}/{len(tests)}: {test_name}")
            try:
                result = test_fn(client)
                run.tests.append(result)
                status = "PASS" if result.passed else "FAIL"
                log(f"  {status} ({result.duration:.1f}s)")
                if result.details:
                    log(f"  Details: {result.details}")
                if result.error:
                    log(f"  Error: {result.error}")
            except Exception as e:
                result = TestResult(
                    name=test_name,
                    error=f"Exception: {e}",
                    duration=0,
                )
                run.tests.append(result)
                log(f"  FAIL (exception: {e})")

            # Stop after critical failure (can't continue)
            if i == 1 and not run.tests[-1].passed:
                log("\n  Critical failure — stopping remaining tests.")
                break

    except Exception as e:
        log(f"FATAL: {e}")
    finally:
        client.stop()
        run.end_time = datetime.now(timezone.utc).isoformat()

    # Summary
    run.passed = sum(1 for t in run.tests if t.passed)
    run.failed = sum(1 for t in run.tests if not t.passed)

    log(f"\n{'='*60}")
    log(f"RESULTS: {run.passed}/{len(run.tests)} passed, {run.failed} failed")
    log(f"{'='*60}")

    for t in run.tests:
        status = "PASS" if t.passed else "FAIL"
        log(f"  [{status}] {t.name} ({t.duration:.1f}s)")
        if t.error:
            log(f"         {t.error}")

    # Save results
    results_file = WORK_DIR / "test_results.json"
    results_data = {
        "model_id": run.model_id,
        "start_time": run.start_time,
        "end_time": run.end_time,
        "passed": run.passed,
        "failed": run.failed,
        "tests": [
            {
                "name": t.name,
                "passed": t.passed,
                "duration": t.duration,
                "error": t.error,
                "details": t.details,
            }
            for t in run.tests
        ],
    }
    results_file.write_text(json.dumps(results_data, indent=2), encoding="utf-8")
    log(f"\nResults saved to: {results_file}")

    return 0 if run.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
