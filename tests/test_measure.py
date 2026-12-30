import json

import pytest

from mitgeurim.measure import compare, disagreement, file_name, is_quoted, measure
from mitgeurim.plan import clean, normal, order, plan_prompt, read_choice, read_plan, read_questions, same
from mitgeurim.report import again_text, percent, spread, wording_note
from mitgeurim.runner import CallError


def plans(*rows):
    return [{"answers": [{"choice": c, "quote": q} for c, q in row], "files": [], "not_doing": [], "done": ""} for row in rows]


@pytest.mark.parametrize(
    ("counts", "value"),
    [
        ([6], 0),
        ([5, 1], 10 / 30),  # 30 ordered pairs, 20 inside the group of five
        ([3, 3], 18 / 30),
        ([2, 2, 2], 24 / 30),
        ([1, 1, 1], 1),
        ([1], 0),
        ([], 0),
    ],
)
def test_disagreement_against_pairs_counted_by_hand(counts, value):
    assert disagreement(counts) == pytest.approx(value)


def test_percent_rounds_half_up():
    assert [percent(v) for v in (0.125, 0.333, 0.6, 0, None)] == ["13%", "33%", "60%", "0%", "not measured"]


def test_kinds_counts_and_average():
    questions = [{"question": q, "options": ["x", "y"]} for q in ("Q1", "Q2", "Q3", "Q4")]
    source = "Write it in plain Python please"
    result = measure(
        questions,
        plans(
            [("SQLite", ""), ("Python", "in plain Python"), ("JSON", ""), ("x", "")],
            [("sqlite.", ""), ("python", "In plain python."), ("JSON", "made up words"), ("", "")],
            [("CSV", ""), ("Python", ""), ("JSON", ""), ("", "")],
        ),
        source,
    )
    assert [p["kind"] for p in result["points"]] == ["open", "settled", "assumed", "unmeasured"]
    assert result["points"][0]["answers"] == [
        {"answer": "SQLite", "runs": 2, "own_words": True, "wordings": ["SQLite"]},
        {"answer": "CSV", "runs": 1, "own_words": True, "wordings": ["CSV"]},
    ]
    assert result["points"][0]["disagreement"] == 0.6667  # 4 of 6 ordered pairs differ
    assert result["average_disagreement"] == 0.2222  # (2/3 + 0 + 0) / 3, the unmeasured one is left out
    assert result["points"][1]["quoted_by"] == 2
    assert result["points"][2]["quoted_by"] == 0


def test_own_words_resting_on_the_same_quote_are_one_answer():
    source = "Rename the .jpg files directly inside photos/. Keep a log."
    question = [{"question": "Which files?", "options": ["all images", "jpg and png"]}]
    rows = plans(
        [("only .jpg, no subfolders", "the .jpg files directly inside photos/")],
        [(".jpg files only", ".jpg files directly")],
        [("just the jpegs", "")],
        [("jpg and png", "the .jpg files")],
    )
    point = measure(question, rows, source)["points"][0]
    assert [(a["answer"], a["runs"], len(a["wordings"])) for a in point["answers"]] == [("only .jpg, no subfolders", 2, 2), ("jpg and png", 1, 1), ("just the jpegs", 1, 1)]
    assert point["disagreement"] == 0.8333  # of 12 ordered pairs, 2 agree
    assert spread(point) == "only .jpg, no subfolders (2, worded 2 ways), jpg and png (1), just the jpegs (1)"
    assert wording_note(point) == [
        "   Counted as the same answer because of a shared quote: only .jpg, no subfolders / .jpg files only",
        "   2 of these answers are in a run's own words and may mean the same.",
    ]


def test_a_later_answer_can_join_two_groups():
    source = "keep the first name and the last name together"
    rows = plans([("a one", "keep the first name")], [("b two", "the last name")], [("c three", "keep the first name and the last name")])
    assert measure([{"question": "Q", "options": ["x", "y"]}], rows, source)["points"][0]["kind"] == "settled"


def test_listed_options_never_merge_through_a_quote():
    rows = plans([("x", "same words here")], [("y", "same words here")])
    assert measure([{"question": "Q", "options": ["x", "y"]}], rows, "same words here")["points"][0]["kind"] == "open"


def test_exactly_half_quoted_is_not_settled():
    rows = plans([("a", "plain text file")], [("a", "")])
    assert measure([{"question": "Q", "options": ["a", "b"]}], rows, "one plain text file")["points"][0]["kind"] == "assumed"


@pytest.mark.parametrize(
    ("quote", "source", "found"),
    [
        ("Port 80", "use port 8000", False),
        ("port 80", "use Port 80.", True),
        ("port", "a report", False),
        ("CSV", "as CSV", False),  # too short to prove anything
        ("CSV 파일", "결과는 CSV 파일로 저장", True),
        ('the "big"\n file', "Keep the big file", True),
        ("", "anything", False),
        ("limit 1000", "limit 1,000 rows", True),
        ("limit 15 rows", "limit 1.5 rows", False),
        ("pg_dump", "pg_dump의 custom 형식", True),
        ("pg_dump", "pg_dumpall로", False),
        ("曲名だけを印刷", "楽譜を読み、曲名だけを印刷してください", True),
        ("PDFファイル", "楽譜はPDFファイルとして保存", True),
        ("保存成PDF", "请把曲目保存成PDF文件", True),
        ("保存成PDF", "请把曲目保存成PDFA文件", False),
        ("copy 15 files", "copy 1,5 files", False),
    ],
)
def test_quotes_must_stand_in_the_request(quote, source, found):
    assert is_quoted(quote, source) is found


def test_normal_keeps_what_changes_the_meaning():
    assert normal("JSON file.") == normal("json  FILE")
    assert normal("1,000") == normal("1000")
    assert normal("1,234,567") == normal("1234567")
    assert normal("1,5 hours") != normal("15 hours")
    for left, right in (("-5", "5"), ("1.5", "15"), ("C++", "C"), ("C#", "C"), ("12%", "12"), ("> 3", "3"), ("$5", "5")):
        assert normal(left) != normal(right)


def test_options_rotate_and_the_answer_is_mapped_back():
    options = ["red", "green", "blue"]
    assert [order(3, run) for run in range(4)] == [[0, 1, 2], [1, 2, 0], [2, 0, 1], [0, 1, 2]]
    assert [read_choice({"choice": "A"}, options, run) for run in range(3)] == ["red", "green", "blue"]
    prompt = plan_prompt("r", "", [{"question": "Colour?", "options": options}], 1)
    assert "1. Colour?\n   A) green\n   B) blue\n   C) red\n" in prompt


def test_choices_in_other_shapes():
    options = ["red", "green"]
    assert read_choice("b)", options, 0) == "green"
    assert read_choice({"choice": "Green."}, options, 0) == "green"
    assert read_choice({"choice": "other", "other": "RED"}, options, 0) == "red"
    assert read_choice({"choice": "Other", "other": "a warm grey"}, options, 0) == "a warm grey"
    assert read_choice({"choice": "D"}, options, 0) == ""
    assert read_choice(None, options, 0) == ""
    assert read_choice({"choice": "D", "other": "a warm grey"}, options, 0) == "a warm grey"


def test_a_letter_with_the_answer_next_to_it_is_that_answer():
    options = ["Plain text", "HTML page", "CSV"]
    assert [read_choice({"choice": c}, options, run) for run, c in enumerate(("A) Plain text", "C. Plain text", "B: plain text"))] == ["Plain text"] * 3
    assert read_choice({"choice": "C: drive"}, options, 0) == "C: drive"


def test_several_letters_are_mapped_back_to_the_options():
    options = ["red", "green", "blue"]
    assert [read_choice({"choice": "A, B"}, options, run) for run in range(3)] == ["red + green", "green + blue", "red + blue"]
    assert read_choice({"choice": "C and A"}, options, 0) == "red + blue"
    assert read_choice({"choice": "A, H"}, options, 0) == "A, H"
    question = [{"question": "Q", "options": options}]
    rows = [read_plan('{"answers": {"1": {"choice": "A, B"}}}', question, run) for run in range(2)]
    assert measure(question, rows, "")["points"][0]["kind"] == "open"


def test_questions_are_cleaned_and_bad_ones_dropped():
    two = ["1", "2"]
    items = [
        {"question": "A\u001b[31m?", "options": two},
        {"question": "a [31m", "options": two},  # the same question once more
        {"question": "B", "options": ["same", "Same."]},
        7,
        {"question": "C\ud800", "options": two},
    ]
    text = "Sure {x}: " + json.dumps({"questions": items})
    assert [q["question"] for q in read_questions(text, 10)] == ["A [31m?", "C"]
    assert len(read_questions(text, 1)) == 1
    with pytest.raises(CallError):
        read_questions('{"questions": []}', 5)
    with pytest.raises(CallError):
        read_questions("no json here " + "{" * 5000, 5)


def test_plan_without_answers_is_refused():
    with pytest.raises(CallError):
        read_plan('{"answers": {}}', [{"question": "Q", "options": ["a", "b"]}], 0)


def test_clean_shortens_and_removes_line_breaks():
    assert clean("a\nb\u202e c") == "a b c"
    assert len(clean("x" * 500)) == 300
    assert clean(["list"]) == ""


def test_file_names_lose_remarks():
    assert file_name("./src\\a.py (the program)") == "src/a.py"
    assert file_name("a.py (new): reads (all) files") == "a.py"
    assert file_name("(draft)") == "(draft)"


def test_compare():
    def result(*kinds):
        return {"points": [{"number": i, "kind": k, "disagreement": 0.5 if k == "open" else 0} for i, k in enumerate(kinds, 1)]}

    changes = compare(result("open", "open", "assumed", "settled", "open"), result("settled", "open", "open", "settled", "unmeasured"))
    assert {k: [p["after"]["number"] for p in v] for k, v in changes.items()} == {"closed": [1], "still_open": [2], "newly_open": [3], "newly_settled": [], "no_longer_settled": [], "unmeasured": [5]}
    changes = compare(result("assumed", "settled", "unmeasured", "unmeasured", "assumed"), result("settled", "assumed", "assumed", "settled", "assumed"))
    assert {k: [p["after"]["number"] for p in v] for k, v in changes.items()} == {"closed": [], "still_open": [], "newly_open": [], "newly_settled": [1, 4], "no_longer_settled": [2], "unmeasured": []}


def test_options_that_differ_only_in_signs_stay_apart():
    for left, right in (("YYYY-MM-DD", "YYYY_MM_DD"), ("\u2265 3", "\u2264 3"), ("/tmp", "tmp"), ("5\u20ac", "5\u00a3")):
        assert same(left) != same(right)
        text = json.dumps({"questions": [{"question": "Q", "options": [left, right]}]})
        assert read_questions(text, 5)[0]["options"] == [left, right]
        rows = plans([(left, "")], [(right, "")])
        assert measure([{"question": "Q", "options": [left, right]}], rows, "")["points"][0]["kind"] == "open"
    assert same("JSON file.") == same("json  FILE")
    assert same("one-page report") == same("One page report")


def test_a_long_quote_is_not_cut_before_the_check():
    source = " ".join(f"word{i}" for i in range(100))
    answer = json.dumps({"answers": {"1": {"choice": "A", "quote": source}}})
    question = [{"question": "Q", "options": ["a", "b"]}]
    rows = [read_plan(answer, question, 0)] * 2
    point = measure(question, rows, source)["points"][0]
    assert point["kind"] == "settled"
    assert len(point["quote"]) == 300


def test_a_point_that_was_not_measured_before_is_not_said_to_have_agreed():
    question = [{"question": "Q", "options": ["x", "y"]}]
    before = {"result": measure(question, plans([("", "")], [("", "")]), "")}
    after = {"request_file": "r.md", "failed": [], "result": measure(question, plans([("x", "")], [("y", "")]), "")}
    usage = {"new_calls": 0, "reused": 0, "cost_usd": 0, "cost_unknown": 0}
    text = again_text(before, after, compare(before["result"], after["result"]), usage)
    assert "## Open now, not open before\n\n- Q\n  Before: no answer. Now: x (1), y (1)." in text
