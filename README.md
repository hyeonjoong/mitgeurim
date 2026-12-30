# mitgeurim

Find where a request to an AI agent is unclear by asking a cheap model several times and counting where its plans differ.

An agent that gets an incomplete request rarely stops to ask. It fills the gaps with its own choices and you find out at the end of a long run. Asking a model whether a request is clear is not reliable: a study of agents on software tasks found that models struggle to tell well-specified from underspecified instructions, and that their results improved clearly when they could ask for the missing information ([arXiv 2502.13069](https://arxiv.org/abs/2502.13069)). ClarifyGPT finds ambiguous requirements by comparing several generated programs, and asking questions where they disagree raised GPT-4 from 70.96% to 80.80% on one benchmark ([arXiv 2310.10996](https://arxiv.org/abs/2310.10996)).

mitgeurim takes the same idea to a request in plain words, before any work is done. It compares short plans, not programs. A mitgeurim is the light sketch under a painting.

[한국어 안내](https://github.com/hyeonjoong/mitgeurim/blob/main/README.ko.md) | [Design notes (Korean)](https://github.com/hyeonjoong/mitgeurim/blob/main/docs/planning.ko.md)

## What is shown and what is not

- The idea was that disagreement between runs marks what is unclear. In the trial, disagreement alone did not separate clear requests from vague ones.
- What did separate them is a second count: how many questions all runs answer alike, with most of them quoting words that really stand in the request or the notes. With the same questions, a clearer version had more of these in all five pairs tried.
- One counting rule, answers that rest on the same quote count as one, was added after seeing the answers of the first four pairs. The low disagreement of the clear versions there (11%) depends on that rule and proves nothing. In a fifth pair, made after the rule, disagreement did not fall (26% before, 27% after).
- So the tool shows you which choices a model would make for you and which of them your text settles. It is not a score for a request, and nobody has tested whether the final work gets better. Five invented pairs and one model are a small trial.

## What you get

The request was: "The photos in the folder photos/ have messy names. Please write a script that cleans them up so they are in a sensible order." This is real output, shortened:

```text
- Open, the runs decided differently: 4
- Assumed by every run, not in the request: 6
- Settled by the request: 0

## Open points, most disagreement first

1. Which files count as photos?
   Images plus RAW formats (cr2, nef, arw, dng) (3), Only common image extensions (jpg, jpeg, png, heic) (2). Two runs differ 60% of the time.
2. Should the original files be kept or changed?
   Copy them to a new output folder and leave originals untouched (4), Rename the files in place in photos/ (1). Two runs differ 40% of the time.

## Assumed by every run, not in the request

- What language and environment should the script be written in? Python using third-party packages such as Pillow or exifread

## Proposed addition to the request

- Which files count as photos? ____ (runs chose: ...)
- What language and environment should the script be written in? ____ (every run assumed: ...)
```

The full text is in [examples/rename-report.md](https://github.com/hyeonjoong/mitgeurim/blob/main/examples/rename-report.md).

## Start

```bash
pip install git+https://github.com/hyeonjoong/mitgeurim
```

You need Python 3.11 or newer and Claude Code, or another command that reads a prompt on stdin and prints the answer.

```bash
mitgeurim ask request.md --context CLAUDE.md
```

Fill in the blanks that matter, add them to `request.md`, then look at what changed. The report lists what was closed, opened or newly settled:

```bash
mitgeurim again request.md
```

| option | meaning |
|---|---|
| `--context FILE` | project notes. The runs see nothing of your project except this file |
| `--runs N` | independent runs, default 6 |
| `--questions N` | most questions, default 10 |
| `--model NAME` | model for `claude -p`, default haiku |
| `--command "CMD"` | another command. It is started without a shell. Give it to `again` too: a command from a saved file is not started unasked |
| `--max-cost`, `--max-time`, `--timeout`, `--parallel` | limits on dollars, on total time, on one call and on calls at once, default 0.25 dollars, 600 s, 180 s per call, 3 at once |
| `--json` | JSON instead of Markdown |

## How it works

1. One call lists the main decisions of the task as questions with 2 to 4 answers each, whether or not the request settles them.
2. Each run gets the request and the whole list, without tools and in an empty folder. It must choose for every question and copy the words of the request that settle it, if there are any. The order of the answers rotates from run to run, so a habit of picking the first letter shows up as disagreement.
3. The rest is counting, without a model. Different choices make a point open. If all choose the same and most quote words that really stand in the request or the notes, the point is settled. If all choose the same without such words, it is assumed.

Answers in a run's own words count as equal when the words are equal, or when they rest on the same quote. The report then prints every wording, because two different answers can lean on one quote. Quotes with fewer than 4 letters or digits are not accepted.

Every usable answer is saved in `.mitgeurim/` next to the request, which git ignores and, outside Windows, only you can read. An answer is reused only for exactly the same request, notes, questions, command and run number. An answer that is not the expected JSON is reported with its first words and is asked for again next time. The same request asked again costs nothing, and going from 6 to 10 runs pays for 4. The folder holds your request in plain text, so delete it if that matters.

## Tested

The automated tests check the counts and the printed text against cases worked out by hand. They use a stand-in for the model.

First trial with Claude Haiku: four invented requests, each in a vague and a clear version ([examples](https://github.com/hyeonjoong/mitgeurim/tree/main/examples)), 10 questions, 5 runs. Numbers are sums over the four.

| | open | assumed | settled | average disagreement |
|---|---|---|---|---|
| vague request | 16 | 23 | 1 | 19% |
| clear request, same questions (`again`) | 9 | 3 | 28 | 11% |
| clear request, its own new questions (`ask`) | 15 | 8 | 17 | 20% |

- With the same questions, the settled count separated the two versions in all four pairs (0, 0, 1, 0 against 6, 7, 8, 7).
- Disagreement alone did not. With the same questions it fell in three pairs and stayed the same in one. With new questions it was as high for clear requests as for vague ones, because the questions then go into finer detail. Two clear requests had more open points than their vague versions. So do not use the number of open points as a grade for a request.
- Most gaps in the vague requests showed up as assumed and not as open: runs of one model tend to share their defaults. Read that list too.
- The rule about shared quotes was added after the first look at these answers. Before it, the second row read 11, 3, 26 and 21%. The numbers above therefore come from the same data the rule was made for.
- 6 of the 24 points that were not open in the vague version became open in the clear one. In all six a single run differs.
- Asking one vague request 10 times instead of 5 left the same 4 points open.
- One `ask` with 5 runs cost about 0.01 dollars and took about 20 seconds.

A fifth pair (`loans` in the examples) was written and run by another agent, which reviewed this tool, after the counting rules were set: a request for a reminder of overdue loans in a tool library, 10 questions, 5 runs.

| | open | assumed | settled | average disagreement |
|---|---|---|---|---|
| vague request | 5 | 5 | 0 | 26% |
| clear request, same questions (`again`) | 6 | 0 | 4 | 27% |
| clear request, its own new questions (`ask`) | 3 | 3 | 4 | 14% |

- The settled count rose again, from 0 to 4. Open points rose from 5 to 6 and disagreement did not fall.
- In five of the six open points only one run differed. Some of these runs seem to mean the same as the others and had written it in their own words instead of picking the listed answer. Such points are open only by the count.

The review then corrected some counting errors. Counting the saved answers of all five pairs again gave the same tables, also with the corrections of 0.1.1.

In both trials the lists react to a clearer request. Whether the final work gets better was not tested.

## Limits

- It measures one model. Another model, or the expensive one you will use, can have other defaults.
- It can only find gaps that the list of questions covers. The list is made by one call, and its suggested answers steer the runs.
- One run that differs can be chance. `again` can close such a point by chance too.
- It checks that a quote stands in the request, not that the quote supports the choice.
- Two answers in a run's own words with different quotes can mean the same and still count as different. The report says where this is possible.
- Before each call, the cost of the dearest call so far is set aside for it and for every running call. The total can still pass the limit when a call costs more than all before it, and always by the first call, whose cost is not known. A command that reports no cost is not limited by it.
- Instructions inside the request or the notes reach the planning model. In a check, a request that said to answer every question with A was obeyed. Because the order of the answers rotates, all 10 points came out open. The runs have no tools, so the harm is a wrong report. Do not trust the counts for text that you did not write.
- Your request and the context file go to the model provider.

## Related tools

[ClarifyGPT](https://github.com/ClarifyGPT/ClarifyGPT) is research code for function-level code generation. The clarify command of [spec-kit](https://github.com/github/spec-kit) lets one model scan a spec against a list of categories and ask up to 5 questions; it writes the answers into the spec for you, which mitgeurim does not. A short search on 2026-12-30 found no tool that samples plans for a request in plain words, which does not mean there is none.

## Development

```bash
pip install -e ".[test]"
```

```bash
pytest -n 2
```

No dependencies. MIT license.
