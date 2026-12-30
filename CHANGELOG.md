# Changelog

## 0.1.1 (2026-12-30)

- `again` started whatever command stood in the saved round, so a project folder from someone else could run a program. Now only the Claude Code command of this tool is reused. Another command must be given again with `--command`.
- An answer such as "A) Plain text" instead of "A" counted as the run's own words. Because the letters rotate, equal answers were shown as open. An answer such as "A, B" was compared by its letters, so different choices could be shown as agreed.
- Quotes from Japanese and Chinese requests were not found, because those texts have no spaces between words. Settled points were shown as assumed.
- "1,5" was read as 15.
- When some runs skipped a question, the report still said that every run assumed the answer. It now says how many answered.
- The report of `again` left out points that became settled or were no longer settled. It lists both.
- A Korean file name typed by hand and the same name completed by the shell on macOS counted as two files, so `again` found no saved round.

## 0.1.0 (2026-12-30)

First release: `mitgeurim ask` collects questions about a request, lets several independent runs of a cheap model answer them and lists where they differ, what all of them assumed and what the request settles. `mitgeurim again` asks the same questions after a change. Answers are saved, with limits on cost and time.
