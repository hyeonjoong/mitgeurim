# What changed for request.md

The same 10 questions were asked again of 5 runs.

- Open before: 4, now: 3
- Assumed before: 6, now: 0
- Settled before: 0, now: 7
- Average disagreement (how often two runs differ on a question) before: 18%, now: 12%

## Closed

- Should the original files be kept or changed? Rename the files in place in photos/ (from: "Rename in place, no copies.")
- Which files count as photos? only .jpg files directly in photos/, no subfolders (from: "the .jpg files directly inside the folder photos/")
  Counted as the same answer because of a shared quote: only .jpg files directly in photos/, no subfolders / Only .jpg files directly in photos/, no subfolders and no other types / only .jpg files directly in photos/ / Only .jpg files directly in photos/, no subfolders or other types / Only .jpg files directly inside photos/, no subfolders or other types
- What happens when metadata is missing or unreadable? Skip them and leave their names unchanged (from: "Files without that EXIF field keep their name and are listed at the end.")
- How should duplicate or conflicting names be handled? Refuse to run until the conflict is resolved manually (from: "If a target name already exists, stop before renaming anything, with exit code 1.")

## Open now, not open before

- What output or reporting should the script produce?
  Before: A dry-run preview that writes nothing unless confirmed (5). Now: A dry-run preview that writes nothing unless confirmed (4), Printed list of old-to-new name changes (1).
- How should the result be checked?
  Before: Write automated tests with fixture images (5). Now: Run it on a copy of sample photos and inspect the output by hand (4), Write automated tests with fixture images (1).
- What must stay untouched?
  Before: File contents and image data (rename only, never re-encode) (5). Now: File contents and image data (rename only, never re-encode) (4), Subfolders and their contents inside photos/ (1).

Only the old questions were asked. A change can raise new ones: `mitgeurim ask` makes a new list.

New calls: 0, answers reused from earlier: 5, cost $0.0000.
