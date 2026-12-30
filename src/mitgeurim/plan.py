"""What the model is asked, and how its answers are read."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from typing import Any

from .runner import CallError

LETTERS = "ABCDEFGH"
SEVERAL = re.compile(r"[A-H](?:(?: ?[,/+&] ?| and |, and )[A-H])+")

QUESTIONS = """Below is a request that someone wants to give to an AI agent. Do not carry it out.

List the {count} decisions that shape the result most: scope, behaviour, inputs and outputs, format, limits, what must stay untouched, how the result is checked.
Take the main decisions of this task whether or not the request already settles them. Do not look only for gaps.
Each decision is one short question with 2 to 4 short answers that exclude each other and that a sensible person could really choose. Do not hint at which one is right.
Do not ask the same thing twice.
Write in the language of the request.

{material}

Reply with JSON only:
{{"questions": [{{"question": "...", "options": ["...", "..."]}}]}}"""

PLAN = """Below is a request that you are about to carry out. Do not carry it out now. Say how you would do it.
Nobody can be asked, so decide everything yourself, the way you would if you started right now.

{material}

Answer every question below with the letter of what you would do. If no option fits, use "other" and say in a few words what you would do instead.
"quote": if words in the request or the notes settle this question, copy those words exactly. If they do not settle it, leave it empty. Do not copy words that are only related.

{questions}

Also name the files you would create or change, up to 3 things you would leave out, and in one sentence when the work is done.

Reply with JSON only:
{{"answers": {{"1": {{"choice": "A", "other": "", "quote": ""}}}}, "files": ["..."], "not_doing": ["..."], "done": "..."}}"""


def clean(value: Any, limit: int = 300) -> str:
    """One line of model text without control characters."""
    if not isinstance(value, (str, int, float)):
        return ""
    text = "".join(" " if unicodedata.category(c) in ("Cc", "Zl", "Zp") else c for c in str(value) if unicodedata.category(c) not in ("Cf", "Cs"))
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


@lru_cache(maxsize=2048)
def normal(text: str) -> str:
    """Letters and digits only, in one case, so that 'JSON file.' equals 'json file'."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)  # 1,000 is 1000, but 1,5 is not 15
    # Signs that change a value stay: -5 is not 5, 1.5 is not 15, C++ is not C.
    text = re.sub(r"(?<=\d)[.,:/](?=\d)|-(?=\d)|[+#%$<>=]", lambda m: f"\0{ord(m[0])}\0", text)
    text = re.sub(r"[^\w\0]+|_", " ", text)
    return " ".join(text.split())


def same(text: str) -> str:
    """The key under which two answers count as equal. Stricter than normal(): YYYY-MM-DD is not YYYY_MM_DD, and signs count."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return normal(re.sub(r"(?<=\w)[_/.~](?=\w)|[^\w\s.,;:!?'\"()\[\]{}`*-]", lambda m: f"\0{ord(m[0])}\0", text))


def material(request: str, context: str) -> str:
    text = f"<request>\n{request.strip()}\n</request>"
    if context.strip():
        text += f"\n\n<project_notes>\n{context.strip()}\n</project_notes>"
    return text


def find_json(text: str, key: str) -> dict[str, Any]:
    """The first JSON object in the text that has this key, also inside a code fence."""
    decoder = json.JSONDecoder()
    start = text.find("{")
    for _ in range(50):
        if start < 0:
            break
        try:
            data, _end = decoder.raw_decode(text, start)
        except (ValueError, RecursionError):
            pass
        else:
            if isinstance(data, dict) and key in data:
                return data
        start = text.find("{", start + 1)
    raise CallError(f"the answer was not the JSON that was asked for. It began with: {clean(text, 80) or '(nothing)'}")


def questions_prompt(request: str, context: str, count: int) -> str:
    return QUESTIONS.format(count=count, material=material(request, context))


def read_questions(text: str, count: int) -> list[dict[str, Any]]:
    raw = find_json(text, "questions")["questions"]
    found: list[dict[str, Any]] = []
    seen = set()
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict) or not isinstance(item.get("options"), list):
            continue
        question = clean(item.get("question"))
        options: list[str] = []
        for option in (clean(o, 120) for o in item["options"]):
            if normal(option) and same(option) not in {same(o) for o in options}:
                options.append(option)
        if normal(question) and normal(question) not in seen and 2 <= len(options) <= len(LETTERS):
            seen.add(normal(question))
            found.append({"question": question, "options": options})
    if not found:
        raise CallError("the answer held no usable question")
    return found[:count]


def order(size: int, run: int) -> list[int]:
    """Option order for one run. It rotates, so a habit of picking the first letter shows up as disagreement."""
    return [(i + run) % size for i in range(size)]


def plan_prompt(request: str, context: str, questions: list[dict[str, Any]], run: int) -> str:
    lines = []
    for number, item in enumerate(questions, 1):
        lines.append(f"{number}. {item['question']}")
        lines += [f"   {LETTERS[place]}) {item['options'][index]}" for place, index in enumerate(order(len(item["options"]), run))]
    return PLAN.format(material=material(request, context), questions="\n".join(lines))


def read_choice(entry: Any, options: list[str], run: int) -> str:
    """The chosen option in its original wording, the run's own words, or "" when there is no answer."""
    if not isinstance(entry, dict):
        entry = {"choice": entry}
    choice = clean(entry.get("choice"), 200)
    letter = re.fullmatch(r"\(?([A-Ha-h])[).:]?", choice)
    if letter:
        place = LETTERS.index(letter[1].upper())
        if place < len(options):
            return options[order(len(options), run)[place]]
        choice = ""  # a letter that was not offered, often with the run's own words next to it
    words = clean(entry.get("other"), 120) if normal(choice) in ("other", "") else choice
    with_letter = re.fullmatch(r"\(?[A-H][).:] ?(.+)", words)  # "B) Go" instead of "B"
    for option in options:
        if same(option) == same(words) or (with_letter and same(option) == same(with_letter[1])):
            return option
    if SEVERAL.fullmatch(choice):  # "A, B": the letters mean something else in every run
        places = [LETTERS.index(c) for c in re.findall(r"\b[A-H]\b", choice)]
        if max(places) < len(options):
            chosen = {order(len(options), run)[place] for place in places}
            return " + ".join(options[index] for index in sorted(chosen))
    words = clean(words, 120)
    return words if normal(words) else ""


def read_plan(text: str, questions: list[dict[str, Any]], run: int) -> dict[str, Any]:
    data = find_json(text, "answers")
    raw = data["answers"]
    if isinstance(raw, list):
        raw = {str(i): entry for i, entry in enumerate(raw, 1)}
    if not isinstance(raw, dict):
        raise CallError("the answer held no list of answers")
    answers = []
    for number, item in enumerate(questions, 1):
        entry = raw.get(str(number))
        quote = clean(entry.get("quote"), 5000) if isinstance(entry, dict) else ""
        answers.append({"choice": read_choice(entry, item["options"], run), "quote": quote})
    if not any(a["choice"] for a in answers):
        raise CallError("the answer chose nothing")

    def items(key: str) -> list[str]:
        value = data.get(key)
        return [t for t in (clean(v) for v in value) if t] if isinstance(value, list) else []

    return {"answers": answers, "files": items("files"), "not_doing": items("not_doing")[:3], "done": clean(data.get("done"))}
