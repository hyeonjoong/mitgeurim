We run a small lending library for tools. Write a Python 3.11 script `remind.py` (standard library only) that prints reminder texts for overdue loans.
- Input: `loans.csv` with the columns borrower, email, tool, due_date (YYYY-MM-DD), returned (yes or no). Do not change this file.
- A loan is overdue when returned is "no" and due_date is before today. Today can be set with `--today YYYY-MM-DD`.
- Send nothing. Print one text per borrower to standard output, sorted by borrower name, listing all their overdue tools with the number of days late.
- Tone: friendly, two sentences, in English. No fees, no threats, no mention of other borrowers.
- Rows with a missing or unreadable due_date: skip them and write their line number to standard error.
- Done when `test_remind.py` (pytest) covers one overdue loan, one returned loan and one broken row. No README, no scheduling, no database.
