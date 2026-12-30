"""Command line: ask, again."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shlex
import sys
import unicodedata
from pathlib import Path
from typing import Any

from . import __version__, plan, report
from .measure import compare, measure
from .runner import CallError, Problem, Runner, default_command, split_command, write_text

LARGEST = 200_000
RETRY = "Good answers are saved, others are not, so the same command tries only those again."


def read_file(path: Path, what: str) -> str:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise Problem(f"The {what} does not exist: {path}") from None
    except UnicodeDecodeError:
        raise Problem(f"The {what} is not UTF-8 text: {path}") from None
    except OSError as error:
        raise Problem(f"The {what} cannot be read: {path} ({error.strerror})") from None
    if not text.strip():
        raise Problem(f"The {what} is empty: {path}")
    if len(text) > LARGEST:
        raise Problem(f"The {what} is longer than {LARGEST:,} characters: {path}")
    return text


def store_for(request: Path) -> Path:
    return request.resolve().parent / ".mitgeurim"


def round_file(request: Path) -> Path:
    # macOS hands out one Korean file name in two forms, typed (NFC) and completed by the shell (NFD).
    name = unicodedata.normalize("NFC", request.resolve().name)
    return store_for(request) / "rounds" / f"{name}-{hashlib.sha256(name.encode('utf-8')).hexdigest()[:8]}.json"


def load_round(request: Path) -> dict[str, Any]:
    path = round_file(request)
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["format"] != 1 or not isinstance(record["command"], list):
            raise ValueError
        return record
    except FileNotFoundError:
        raise Problem(f"Nothing is saved for {request}. Start with: mitgeurim ask {request}") from None
    except (OSError, ValueError, KeyError, TypeError):
        raise Problem(f"The saved round cannot be read: {path}. Delete it and start with mitgeurim ask.") from None


def saved_command(record: dict[str, Any]) -> list[str]:
    """The command of the last round, if it is Claude Code as this tool starts it. The folder can come with someone else's project."""
    command = record["command"]
    if len(command) > 3 and command == default_command(command[3]):
        return command
    shown = plan.clean(shlex.join(map(str, command)))
    raise Problem(f"The last round used another command, and a command from a saved file is not started unasked. If you know it, give it again with --command. It was: {shown}")


def make_runner(args: argparse.Namespace, command: list[str]) -> Runner:
    store = store_for(args.file)
    store.mkdir(mode=0o700, exist_ok=True)  # the answers show what the request is about
    ignore = store / ".gitignore"
    if not ignore.exists():
        write_text(ignore, "*\n")
    return Runner(command, store, args.max_cost, args.max_time, args.timeout, args.parallel)


def run_plans(runner: Runner, args: argparse.Namespace, request: str, context: str, questions: list[dict[str, Any]], runs: int) -> dict[str, Any]:
    prompts = [plan.plan_prompt(request, context, questions, run) for run in range(runs)]
    answers = runner.ask_many(prompts, lambda run, text: plan.read_plan(text, questions, run))
    plans = [a for a in answers if not isinstance(a, CallError)]
    failed = [str(a) for a in answers if isinstance(a, CallError)]
    if len(plans) < 2:
        raise Problem(f"Only {len(plans)} of {runs} runs gave a usable plan, and at least 2 are needed. First reason: {failed[0]}. {RETRY} {report.usage_line(usage_of(runner))}")
    return {
        "format": 1,
        "request_file": args.file.name,
        "request": request,
        "context_file": str(args.context.resolve()) if args.context else "",
        "context": context,
        "command": runner.command,
        "asked_runs": runs,
        "failed": failed,
        "questions": questions,
        "result": measure(questions, plans, request + "\n\0\n" + context),
    }


def usage_of(runner: Runner) -> dict[str, Any]:
    return {"new_calls": runner.paid, "reused": runner.saved, "cost_usd": round(runner.cost, 6), "cost_unknown": runner.cost_unknown}


def show(data: dict[str, Any], text: str, as_json: bool) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2) if as_json else text, end="\n" if as_json else "")


def ask(args: argparse.Namespace) -> None:
    request = read_file(args.file, "request")
    context = read_file(args.context, "context file") if args.context else ""
    runner = make_runner(args, split_command(args.command) if args.command else default_command(args.model or "haiku"))
    try:
        questions = runner.ask(plan.questions_prompt(request, context, args.questions), 0, lambda text: plan.read_questions(text, args.questions))
    except CallError as error:
        raise Problem(f"The list of questions could not be made: {error}. {RETRY} {report.usage_line(usage_of(runner))}") from None
    record = run_plans(runner, args, request, context, questions, args.runs or 6)
    write_text(round_file(args.file), json.dumps(record, ensure_ascii=False, indent=2))
    usage = usage_of(runner)
    show({**record, "usage": usage}, report.ask_text(record, usage), args.json)


def again(args: argparse.Namespace) -> None:
    before = load_round(args.file)
    request = read_file(args.file, "request")
    if args.context is None and before["context_file"]:
        args.context = Path(before["context_file"])
    context = read_file(args.context, "context file") if args.context else ""
    if (request, context) == (before["request"], before["context"]):
        raise Problem("Neither the request nor the context changed since the last round, so there is nothing to compare.")
    command = split_command(args.command) if args.command else default_command(args.model) if args.model else saved_command(before)
    if command != before["command"]:
        print("Note: another command or model than last time. A difference can come from that and not from the request.", file=sys.stderr)
    runner = make_runner(args, command)
    record = run_plans(runner, args, request, context, before["questions"], args.runs or before["asked_runs"])
    changes = compare(before["result"], record["result"])
    write_text(round_file(args.file), json.dumps(record, ensure_ascii=False, indent=2))
    usage = usage_of(runner)
    show({"before": before["result"], **record, "changes": changes, "usage": usage}, report.again_text(before, record, changes, usage), args.json)


def number(kind: type, low: float, high: float):
    def read(text: str):
        try:
            value = kind(text)
        except ValueError:
            value = math.nan
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"{text!r} is not a number from {low:g} to {high:g}")
        return value

    return read


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="mitgeurim", description="Find where a request is unclear by counting where independent plans differ.")
    top.add_argument("--version", action="version", version=__version__)
    commands = top.add_subparsers(dest="name", required=True)
    for name, function, text in (("ask", ask, "make a list of questions and count the answers"), ("again", again, "ask the same questions after the request was changed")):
        sub = commands.add_parser(name, help=text, description=text)
        sub.set_defaults(function=function)
        sub.add_argument("file", type=Path, help="the request as a text file")
        sub.add_argument("--context", type=Path, help="project notes that the agent will also see")
        sub.add_argument("--runs", type=number(int, 2, 30), help="independent runs (default 6, or as many as last time)")
        if name == "ask":
            sub.add_argument("--questions", type=number(int, 1, 20), default=10, help="most questions to ask (default 10)")
        which = sub.add_mutually_exclusive_group()
        which.add_argument("--model", help="model for claude -p (default haiku)")
        which.add_argument("--command", help="another command that reads the prompt on stdin and prints the answer")
        sub.add_argument("--max-cost", type=number(float, 0, 1000), default=0.25, help="start no call that could bring the total above this many dollars (default 0.25)")
        sub.add_argument("--max-time", type=number(float, 1, 86400), default=600, help="seconds for everything (default 600)")
        sub.add_argument("--timeout", type=number(float, 1, 86400), default=180, help="seconds for one call (default 180)")
        sub.add_argument("--parallel", type=number(int, 1, 10), default=3, help="calls at the same time (default 3)")
        sub.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    return top


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    try:
        args.function(args)
    except Problem as problem:
        print(f"mitgeurim: {problem}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"mitgeurim: cannot read or write {error.filename or 'a file'}: {error.strerror}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("mitgeurim: stopped. Finished answers are saved.", file=sys.stderr)
        return 130
    return 0
