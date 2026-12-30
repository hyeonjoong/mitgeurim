"""Turn the counts into text. The text is Markdown that also reads well in a terminal."""

from __future__ import annotations

from typing import Any

from .measure import by_kind


def percent(value: float | None) -> str:
    return "not measured" if value is None else f"{int(value * 100 + 0.5)}%"


def spread(point: dict[str, Any]) -> str:
    parts = [f"{a['answer']} ({a['runs']}" + (f", worded {len(a['wordings'])} ways" if len(a["wordings"]) > 1 else "") + ")" for a in point["answers"]]
    return ", ".join(parts)


def only_some(point: dict[str, Any], runs: int) -> str:
    return "" if point["answered"] == runs else f" (only {point['answered']} of {runs} runs answered)"


def joined(point: dict[str, Any]) -> list[str]:
    """The other wordings behind an answer. They were counted as one because of a shared quote, which can be wrong."""
    return [f"  Counted as the same answer because of a shared quote: {' / '.join(a['wordings'])}" for a in point["answers"] if len(a["wordings"]) > 1]


def wording_note(point: dict[str, Any]) -> list[str]:
    own = sum(a["own_words"] for a in point["answers"])
    return [" " + line for line in joined(point)] + [f"   {own} of these answers are in a run's own words and may mean the same."] if own > 1 else []


def blank(point: dict[str, Any], remark: str) -> str:
    return f"- {point['question']} ____ ({remark})".replace("```", "'''")  # stay inside the code block


def usage_line(usage: dict[str, Any]) -> str:
    text = f"New calls: {usage['new_calls']}, answers reused from earlier: {usage['reused']}, cost ${usage['cost_usd']:.4f}"
    if usage["cost_unknown"]:
        text += f" plus {usage['cost_unknown']} calls whose cost was not reported"
    return text + "."


def missing(record: dict[str, Any]) -> list[str]:
    if not record["failed"]:
        return []
    return [f"{len(record['failed'])} of {record['asked_runs']} runs gave nothing usable. First reason: {record['failed'][0]}.", ""]


def not_measured(result: dict[str, Any]) -> list[str]:
    points = by_kind(result, "unmeasured")
    if not points:
        return []
    return ["## Not measured, fewer than two runs answered", "", *[f"- {p['question']}" for p in points], ""]


def addition(result: dict[str, Any]) -> list[str]:
    opened, assumed = by_kind(result, "open"), by_kind(result, "assumed")
    if not opened and not assumed:
        return []
    lines = ["## Proposed addition to the request", "", "Fill in the blanks. Delete the lines that do not matter to you.", "", "```text"]
    lines += [blank(p, f"runs chose: {spread(p)}") for p in opened]
    lines += [blank(p, f"{'every run' if p['answered'] == result['runs'] else str(p['answered']) + ' runs'} assumed: {p['answers'][0]['answer']}") for p in assumed]
    return [*lines, "```", ""]


def ask_text(record: dict[str, Any], usage: dict[str, Any]) -> str:
    result = record["result"]
    opened, assumed, settled = (by_kind(result, kind) for kind in ("open", "assumed", "settled"))
    lines = [f"# Where {record['request_file']} is unclear", ""]
    lines += [f"{result['runs']} independent runs answered {len(result['points'])} questions about the request.", ""]
    lines += [f"- Open, the runs decided differently: {len(opened)}", f"- Assumed by every run, not in the request: {len(assumed)}", f"- Settled by the request: {len(settled)}"]
    lines += ["", "The counts belong to this list of questions. Do not compare them with those of another request.", ""]
    lines += missing(record)
    if opened:
        lines += ["## Open points, most disagreement first", ""]
        for place, p in enumerate(opened, 1):
            lines += [f"{place}. {p['question']}", f"   {spread(p)}. Two runs differ {percent(p['disagreement'])} of the time{only_some(p, result['runs'])}.", *wording_note(p)]
        lines.append("")
    if assumed:
        lines += ["## Assumed by every run, not in the request", "", "Agreement shows what a model does by default. It does not show that you want it.", ""]
        lines += [f"- {p['question']} {p['answers'][0]['answer']}{only_some(p, result['runs'])}" for p in assumed] + [""]
    if settled:
        lines += ["## Settled by the request", ""]
        for p in settled:
            lines += [f'- {p["question"]} {p["answers"][0]["answer"]} (from: "{p["quote"]}"){only_some(p, result["runs"])}', *joined(p)]
        lines.append("")
    lines += not_measured(result)
    lines += plan_rest(result)
    lines += addition(result)
    lines.append(usage_line(usage))
    return "\n".join(lines) + "\n"


def plan_rest(result: dict[str, Any]) -> list[str]:
    lines = ["## Files, left out, done", "", "For reading only. These are free text and are not part of the measure.", ""]
    if result["files"]:
        shown = result["files"][:12]
        more = f", and {len(result['files']) - 12} more" if len(result["files"]) > 12 else ""
        lines.append("- Files: " + ", ".join(f"{f['file']} ({f['runs']})" for f in shown) + more)
    for run, (left_out, done) in enumerate(zip(result["not_doing"], result["done"], strict=True), 1):
        parts = (["leaves out: " + "; ".join(left_out)] if left_out else []) + ([f"done when: {done}"] if done else [])
        if parts:
            lines.append(f"- Run {run} " + ". ".join(parts))
    return [*lines, ""]


def again_text(before: dict[str, Any], record: dict[str, Any], changes: dict[str, list[dict[str, Any]]], usage: dict[str, Any]) -> str:
    result = record["result"]
    lines = [f"# What changed for {record['request_file']}", ""]
    lines += [f"The same {len(result['points'])} questions were asked again of {result['runs']} runs.", ""]
    lines += [f"- {name} before: {len(by_kind(before['result'], kind))}, now: {len(by_kind(result, kind))}" for kind, name in (("open", "Open"), ("assumed", "Assumed"), ("settled", "Settled"))]
    lines += [f"- Average disagreement (how often two runs differ on a question) before: {percent(before['result']['average_disagreement'])}, now: {percent(result['average_disagreement'])}", ""]
    lines += missing(record)
    if changes["closed"]:
        lines += ["## Closed", ""]
        for pair in changes["closed"]:
            new = pair["after"]
            why = f'from: "{new["quote"]}"' if new["kind"] == "settled" else "not in the request, so this may be chance or a new default"
            lines.append(f"- {new['question']} {new['answers'][0]['answer']} ({why}){only_some(new, result['runs'])}")
            lines += joined(new)
        lines.append("")
    for key, title in (("still_open", "Still open"), ("newly_open", "Open now, not open before")):
        if changes[key]:
            lines += [f"## {title}", ""]
            for pair in changes[key]:
                old, new = pair["before"], pair["after"]
                lines += [f"- {new['question']}", f"  Before: {spread(old) or 'no answer'}. Now: {spread(new)}.", *wording_note(new)]
            lines.append("")
    if changes["newly_settled"]:
        lines += ["## Settled now, not settled before", ""]
        for pair in changes["newly_settled"]:
            old, new = pair["before"], pair["after"]
            lines += [f"- {new['question']}", f"  Before: {spread(old) or 'no answer'}. Now: {spread(new)} (from: \"{new['quote']}\").", *joined(new)]
        lines.append("")
    if changes["no_longer_settled"]:
        lines += ["## Assumed now, settled before", ""]
        for pair in changes["no_longer_settled"]:
            old, new = pair["before"], pair["after"]
            lines += [f"- {new['question']}", f"  Before: {spread(old)} (from: \"{old['quote']}\"). Now: {spread(new)}.", *joined(new)]
        lines.append("")
    lines += not_measured(result)
    lines += ["Only the old questions were asked. A change can raise new ones: `mitgeurim ask` makes a new list.", "", usage_line(usage)]
    return "\n".join(lines) + "\n"
