"""Count where the plans agree and where they differ. No model is involved here."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .plan import clean, normal, same

UNSPACED = "\u3005\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"  # Japanese and Chinese put no spaces between words


def disagreement(counts: list[int]) -> float:
    """The share of pairs of runs that gave different answers: 0 when all agree, 1 when all differ."""
    total = sum(counts)
    if total < 2:
        return 0.0
    return 1 - sum(c * (c - 1) for c in counts) / (total * (total - 1))


def is_quoted(quote: str, source: str) -> bool:
    """Whether the words really stand in the source. Very short quotes prove nothing."""
    words = normal(quote)
    if len(words.replace(" ", "")) < 4:
        return False
    # Korean particles follow a word without a space, so a quote may stop before one: "14일" in "14일이", "pg_dump" in "pg_dump의".
    start = "" if re.match(f"[{UNSPACED}]", words[0]) else f"(?<=[ {UNSPACED}])"
    end = "" if re.match(f"[\uac00-\ud7a3{UNSPACED}]", words[-1]) else f"(?=[ \uac00-\ud7a3{UNSPACED}])"
    return re.search(f"{start}{re.escape(words)}{end}", f" {normal(source)} ") is not None


def group(given: list[dict[str, str]], options: list[str], source: str) -> list[dict[str, Any]]:
    """Collect equal answers, largest group first.

    A listed option equals only itself. Answers in a run's own words are equal when the words are, or when
    they rest on the same words of the request: "only .jpg" and ".jpg files only" with one quote are one answer.
    """
    listed = {same(option) for option in options}
    groups: list[dict[str, Any]] = []
    for answer in given:
        key = same(answer["choice"])
        own = key not in listed
        quote = normal(answer["quote"]) if own and is_quoted(answer["quote"], source) else ""
        new = {"own": own, "keys": {key}, "quotes": {quote} if quote else set(), "texts": [answer["choice"]]}
        equal = [g for g in groups if g["own"] == own and (g["keys"] & new["keys"] or any(a in b or b in a for a in g["quotes"] for b in new["quotes"]))]
        for old in equal:
            new = {"own": own, "keys": old["keys"] | new["keys"], "quotes": old["quotes"] | new["quotes"], "texts": old["texts"] + new["texts"]}
        groups = [g for g in groups if g not in equal] + [new]
    return sorted(groups, key=lambda g: (-len(g["texts"]), g["texts"][0]))


def file_name(text: str) -> str:
    """The path alone. Runs like to add a remark such as 'notes.py (new): the program'."""
    return re.sub(r"(?<=\S) \([^()]*\)$", "", text.split(": ")[0]).replace("\\", "/").removeprefix("./")


def measure(questions: list[dict[str, Any]], plans: list[dict[str, Any]], source: str) -> dict[str, Any]:
    points = []
    for index, item in enumerate(questions):
        given = [p["answers"][index] for p in plans if p["answers"][index]["choice"]]
        ranked = group(given, item["options"], source)
        quotes = Counter(a["quote"] for a in given if is_quoted(a["quote"], source))
        value = disagreement([len(g["texts"]) for g in ranked])
        if len(given) < 2:
            kind = "unmeasured"
        elif len(ranked) > 1:
            kind = "open"
        elif 2 * quotes.total() > len(given):
            kind = "settled"
        else:
            kind = "assumed"
        points.append(
            {
                "number": index + 1,
                "question": item["question"],
                "kind": kind,
                "disagreement": round(value, 4),
                "answered": len(given),
                "answers": [{"answer": g["texts"][0], "runs": len(g["texts"]), "own_words": g["own"], "wordings": list({same(t): t for t in reversed(g["texts"])}.values())[::-1]} for g in ranked],
                "quoted_by": quotes.total(),
                "quote": clean(quotes.most_common(1)[0][0]) if quotes else "",
            }
        )
    measured = [p for p in points if p["kind"] != "unmeasured"]
    files: dict[str, list[str]] = {}
    for plan in plans:
        for key, name in {file_name(f).casefold(): file_name(f) for f in reversed(plan["files"])}.items():
            files.setdefault(key, []).append(name)
    return {
        "runs": len(plans),
        "average_disagreement": round(sum(p["disagreement"] for p in measured) / len(measured), 4) if measured else None,
        "points": points,
        "files": [{"file": names[0], "runs": len(names)} for names in sorted(files.values(), key=lambda n: (-len(n), n[0]))],
        "not_doing": [p["not_doing"] for p in plans],
        "done": [p["done"] for p in plans],
    }


def by_kind(result: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    """Points of one kind, most disagreement first."""
    return sorted((p for p in result["points"] if p["kind"] == kind), key=lambda p: (-p["disagreement"], p["number"]))


def compare(before: dict[str, Any], after: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """What happened to each question between two rounds with the same question list."""
    changes: dict[str, list[dict[str, Any]]] = {"closed": [], "still_open": [], "newly_open": [], "newly_settled": [], "no_longer_settled": [], "unmeasured": []}
    for old, new in zip(before["points"], after["points"], strict=True):
        pair = {"before": old, "after": new}
        if new["kind"] == "unmeasured":
            changes["unmeasured"].append(pair)
        elif old["kind"] == "open":
            changes["still_open" if new["kind"] == "open" else "closed"].append(pair)
        elif new["kind"] == "open":
            changes["newly_open"].append(pair)
        elif new["kind"] == "settled" != old["kind"]:
            changes["newly_settled"].append(pair)
        elif old["kind"] == "settled" != new["kind"]:
            changes["no_longer_settled"].append(pair)
    for pairs in changes.values():
        pairs.sort(key=lambda pair: (-pair["after"]["disagreement"], pair["after"]["number"]))
    return changes
