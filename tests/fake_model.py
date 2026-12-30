"""Stands in for the model. Reads the prompt on stdin, logs one file per call and answers from a plan file.

Arguments: folder with script.json. Its "plans" are chosen by the option order in the prompt, so parallel calls stay repeatable.
"""

import json
import re
import sys
import time
import uuid
from pathlib import Path

folder = Path(sys.argv[1])
script = json.loads((folder / "script.json").read_text(encoding="utf-8"))
prompt = sys.stdin.buffer.read().decode("utf-8")
(folder / f"call-{uuid.uuid4().hex}.txt").write_text(prompt, encoding="utf-8")
if script.get("sleep"):
    time.sleep(script["sleep"])
if script.get("fail"):
    sys.stderr.write(script["fail"])
    sys.exit(3)

if "List the" in prompt:
    text = script.get("questions_text") or json.dumps({"questions": script["questions"]}, ensure_ascii=False)
else:
    # The first question has as many options as there are runs, so its first line tells which run this is.
    first = re.search(r"^   A\) (.*)$", prompt, re.M).group(1)
    run = script["questions"][0]["options"].index(first)
    answers = {}
    key = "after" if "CHANGED" in prompt else "plans"
    plan = script[key][run]
    if isinstance(plan, str):
        text = plan
    else:
        blocks = re.split(r"^\d+\. ", prompt, flags=re.M)[1:]
        for number, (wanted, block) in enumerate(zip(plan, blocks, strict=True), 1):
            choice, quote = wanted if isinstance(wanted, list) else (wanted, "")
            letters = {m[2]: m[1] for m in re.finditer(r"^   ([A-H])\) (.*)$", block, re.M)}
            answers[str(number)] = {"choice": letters[choice], "quote": quote} if choice in letters else {"choice": "other", "other": choice, "quote": quote}
        text = "Here it is:\n```json\n" + json.dumps({"answers": answers, "files": ["a.py (main)", "./A.py"], "not_doing": ["sync"], "done": "tests pass"}, ensure_ascii=False) + "\n```"

out = json.dumps({"result": text, "total_cost_usd": script["cost"], "is_error": False}, ensure_ascii=False) if "cost" in script else text
sys.stdout.buffer.write(out.encode("utf-8"))
