Build a command line tool called `jot` for keeping notes, in Python 3.11 with the standard library only.
- Commands: `jot add TEXT`, `jot find WORD`, `jot list`. Nothing else: no edit, no delete, no tags, no sync.
- Store all notes in one plain text file, `~/.jot.txt`, one note per line: ISO date and time, a tab, then the text. Only ever append to this file.
- `jot find` is a case-insensitive substring search and prints matching lines, newest first. `jot list` prints the last 20 notes, newest first.
- When nothing matches, print "no notes" and end with exit code 1.
- Everything goes in one file, `jot.py`, plus `test_jot.py` with pytest tests for all three commands. It is done when those tests pass. No README.
