"""Start the model command, keep to the limits and save every paid answer."""

from __future__ import annotations

import hashlib
import json
import math
import os
import shlex
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any


class CallError(Exception):
    """One call gave nothing usable."""


class Problem(Exception):
    """Something the person has to fix. The text is shown as it is."""


def default_command(model: str) -> list[str]:
    return [
        "claude", "-p", "--model", model, "--strict-mcp-config", "--tools", "", "--setting-sources", "",
        "--no-session-persistence", "--output-format", "json",
    ]  # fmt: skip


def split_command(text: str) -> list[str]:
    """Split a command line into arguments. No shell is involved."""
    try:
        if os.name == "nt":
            parts = [p[1:-1] if len(p) > 1 and p[0] == p[-1] and p[0] in "\"'" else p for p in shlex.split(text, posix=False)]
        else:
            parts = shlex.split(text)
    except ValueError as error:
        raise Problem(f"--command cannot be read: {error}") from None
    if not parts:
        raise Problem("--command is empty.")
    return parts


def find_program(command: list[str]) -> list[str]:
    path = shutil.which(command[0])
    if path is None:
        raise Problem(f"Command not found: {command[0]}. Install it or name another one with --command.")
    # Windows also looks in the current folder, where a project could have planted a file with this name.
    if os.name == "nt" and not Path(command[0]).parent.name and Path(path).resolve().parent == Path.cwd().resolve():
        raise Problem(f"{command[0]} was found only in the current folder. Give its full path with --command if that is intended.")
    return [str(Path(path).absolute()), *command[1:]]


def write_text(path: Path, text: str) -> None:
    """Replace a file in one step, so that a stopped run leaves no half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
        file.write(text)
    os.replace(name, path)


def read_reply(stdout: str) -> tuple[str, float | None, bool]:
    """Text, cost and error mark from Claude Code's JSON result, or the plain output of another command."""
    try:
        data = json.loads(stdout)
    except ValueError:
        return stdout, None, False
    if not isinstance(data, dict) or ("result" not in data and data.get("type") != "result"):
        return stdout, None, False
    cost = data.get("total_cost_usd")
    cost = float(cost) if isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0 else None
    # Claude Code leaves "result" out when it gave up. The cost still counts.
    return str(data.get("result", data.get("subtype", "no result"))), cost, bool(data.get("is_error")) or "result" not in data


class Runner:
    """Calls one command with a prompt on stdin. Costs and time are counted over all calls."""

    def __init__(self, command: list[str], store: Path, max_cost: float, max_time: float, timeout: float, parallel: int = 3):
        self.command = command
        self.program: list[str] | None = None
        self.store = store
        self.max_cost = max_cost
        self.timeout = timeout
        self.parallel = parallel
        self.deadline = time.monotonic() + max_time
        self.lock = threading.Condition()
        self.live: set[subprocess.Popen] = set()
        self.stopped = False
        self.cost = 0.0
        self.cost_unknown = 0
        self.guessed = 0.0  # for calls that were stopped before they reported a cost
        self.largest = 0.0  # the dearest call so far, the estimate for the next one
        self.reserved: list[float] = []  # one estimate for each running call
        self.finished = 0
        self.paid = 0
        self.saved = 0

    def _path(self, prompt: str, number: int) -> Path:
        key = json.dumps([self.command, prompt, number], ensure_ascii=False)
        return self.store / "calls" / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")

    def _kill(self, process: subprocess.Popen) -> None:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=False)
            else:
                os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass
        process.kill()
        process.wait()

    def _reserve(self) -> float:
        """Wait until one more call fits under the cost limit together with the running ones, and set its cost aside.

        The first call runs alone, because nothing is known about the cost before it.
        """
        with self.lock:
            while True:
                left = self.deadline - time.monotonic()
                if self.stopped:
                    raise CallError("stopped")
                if left <= 0:
                    raise CallError("not started, the time limit is reached")
                spent = self.cost + self.guessed
                fits = spent < self.max_cost and spent + sum(self.reserved) + self.largest <= self.max_cost + 1e-9
                if fits and (self.finished or not self.reserved):
                    if self.program is None:
                        self.program = find_program(self.command)
                    self.reserved.append(self.largest)
                    return self.largest
                if not self.reserved:
                    raise CallError(f"not started, one more call could pass the cost limit of ${self.max_cost:g}")
                self.lock.wait(min(left, 1))

    def _run(self, prompt: str) -> tuple[str, float | None]:
        estimate = self._reserve()
        try:
            return self._start(prompt, estimate)
        finally:
            with self.lock:
                self.reserved.remove(estimate)
                self.finished += 1
                self.lock.notify_all()

    def _start(self, prompt: str, estimate: float) -> tuple[str, float | None]:
        limit = max(0.1, min(self.timeout, self.deadline - time.monotonic()))
        # An empty folder: no project files or instructions leak into the plan. Output goes to a file, so a
        # leftover grandchild that holds the pipe open cannot keep us waiting.
        with tempfile.TemporaryDirectory(prefix="mitgeurim-", ignore_cleanup_errors=True) as folder, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            with tempfile.TemporaryFile() as stdin:
                stdin.write(prompt.encode("utf-8"))
                stdin.seek(0)
                try:
                    process = subprocess.Popen(self.program, stdin=stdin, stdout=out, stderr=err, cwd=folder, start_new_session=os.name != "nt")
                except OSError as error:
                    raise CallError(f"the model command could not be started: {error}") from None
            with self.lock:
                self.live.add(process)
                self.paid += 1
                stopped = self.stopped
            try:
                if stopped:  # Ctrl-C came while the command was starting
                    self._kill(process)
                    raise CallError("stopped")
                code = process.wait(timeout=limit)
            except subprocess.TimeoutExpired:
                self._kill(process)
                with self.lock:
                    self.cost_unknown += 1
                    self.guessed += estimate
                raise CallError(f"stopped after {limit:.0f} s") from None
            except BaseException:  # Ctrl-C: the command runs in its own group and would go on
                self._kill(process)
                raise
            finally:
                with self.lock:
                    self.live.discard(process)
            out.seek(0)
            err.seek(0)
            stdout = out.read().decode("utf-8", "replace")
            stderr = err.read().decode("utf-8", "replace")
        text, cost, failed = read_reply(stdout)
        with self.lock:
            if cost is None:
                self.cost_unknown += 1
            else:
                self.cost += cost
                self.largest = max(self.largest, cost)
        if code != 0 or failed:
            detail = " ".join((stderr.strip() or text.strip()).split())[:200]
            raise CallError(f"the model command failed (code {code}): {detail}")
        return text, cost

    def ask(self, prompt: str, number: int, parse: Callable[[str], Any]) -> Any:
        """The parsed answer of call `number` for this prompt, from the saved answers if it is there."""
        path = self._path(prompt, number)
        try:
            saved = parse(json.loads(path.read_text(encoding="utf-8"))["text"])
        except (OSError, ValueError, KeyError, TypeError, CallError):
            pass
        else:
            with self.lock:
                self.saved += 1
            return saved
        text, cost = self._run(prompt)
        answer = parse(text)  # an unreadable answer is not saved, so the next start tries again
        write_text(path, json.dumps({"text": text, "cost_usd": cost}))
        return answer

    def ask_many(self, prompts: list[str], parse: Callable[[int, str], Any]) -> list[Any]:
        """One result or CallError per prompt, in order."""

        def one(number: int) -> Any:
            try:
                return self.ask(prompts[number], number, lambda text: parse(number, text))
            except CallError as error:
                return error

        with ThreadPoolExecutor(max_workers=self.parallel) as pool:
            try:
                return list(pool.map(one, range(len(prompts))))
            except BaseException:
                with self.lock:
                    self.stopped = True
                    self.lock.notify_all()
                    live = list(self.live)
                for process in live:
                    self._kill(process)
                raise
