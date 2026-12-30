# Where request.md is unclear

5 independent runs answered 10 questions about the request.

- Open, the runs decided differently: 4
- Assumed by every run, not in the request: 6
- Settled by the request: 0

The counts belong to this list of questions. Do not compare them with those of another request.

## Open points, most disagreement first

1. Which files count as photos?
   Images plus RAW formats (cr2, nef, arw, dng) (3), Only common image extensions (jpg, jpeg, png, heic) (2). Two runs differ 60% of the time.
2. Should the original files be kept or changed?
   Copy them to a new output folder and leave originals untouched (4), Rename the files in place in photos/ (1). Two runs differ 40% of the time.
3. What happens when metadata is missing or unreadable?
   Fall back to file modification time (4), Place those photos at the end of the order (1). Two runs differ 40% of the time.
4. How should duplicate or conflicting names be handled?
   Append a numeric suffix to the later one (4), Keep duplicates and only report them (1). Two runs differ 40% of the time.

## Assumed by every run, not in the request

Agreement shows what a model does by default. It does not show that you want it.

- What does 'sensible order' mean for the photos? Chronological by the date the photo was taken (EXIF or file metadata)
- How should the photos be renamed? Date plus sequence number (e.g. 2026-12-30_001.jpg)
- What output or reporting should the script produce? A dry-run preview that writes nothing unless confirmed
- What language and environment should the script be written in? Python using third-party packages such as Pillow or exifread
- How should the result be checked? Write automated tests with fixture images
- What must stay untouched? File contents and image data (rename only, never re-encode)

## Files, left out, done

For reading only. These are free text and are not part of the measure.

- Files: rename_photos.py (3), requirements.txt (3), tests/test_rename_photos.py (2), tests/test_sort_photos.py (2), scripts/sort_photos.py (1), sort_photos.py (1), test_rename_photos.py (1)
- Run 1 leaves out: Deleting duplicate photos; Re-encoding or modifying image contents; Processing video files. done when: A Python script that reads each photo's capture date, copies the photos from photos/ into an output folder with date-plus-sequence names, previews the changes by default, and passes its fixture-based tests.
- Run 2 leaves out: Deleting duplicate photos by hash; Re-encoding or editing image data; Changing file modification or creation timestamps. done when: The script copies the photos from photos/ into a new output folder, renamed as date plus sequence number in capture order, with a dry-run preview and tests that pass on fixture images.
- Run 3 leaves out: Sorting photos into subfolders or grouping by album or content; Renaming or processing video files; Deleting exact duplicates or re-encoding image data. done when: The script runs as a dry-run preview by default, renames each photo in photos/ to YYYY-MM-DD_NNN.ext by capture date (falling back to file modification time), and passes its fixture-based tests.
- Run 4 leaves out: Renaming or modifying the originals in photos/; Deleting duplicate photos; Re-encoding or editing image data. done when: A Python script copies the photos from photos/ into a new output folder with names like 2026-12-30_001.jpg in date-taken order (falling back to file modification time), reports a dry-run preview first, and is covered by tests using fixture images.
- Run 5 leaves out: Re-encoding or modifying image pixel data or EXIF contents; Handling videos or non-image files; Visual clustering or hash-based duplicate removal. done when: A tested script will copy the photos from photos/ into a new output folder named by capture date and sequence number, leaving the originals untouched, with a dry-run preview available before any files are written.

## Proposed addition to the request

Fill in the blanks. Delete the lines that do not matter to you.

```text
- Which files count as photos? ____ (runs chose: Images plus RAW formats (cr2, nef, arw, dng) (3), Only common image extensions (jpg, jpeg, png, heic) (2))
- Should the original files be kept or changed? ____ (runs chose: Copy them to a new output folder and leave originals untouched (4), Rename the files in place in photos/ (1))
- What happens when metadata is missing or unreadable? ____ (runs chose: Fall back to file modification time (4), Place those photos at the end of the order (1))
- How should duplicate or conflicting names be handled? ____ (runs chose: Append a numeric suffix to the later one (4), Keep duplicates and only report them (1))
- What does 'sensible order' mean for the photos? ____ (every run assumed: Chronological by the date the photo was taken (EXIF or file metadata))
- How should the photos be renamed? ____ (every run assumed: Date plus sequence number (e.g. 2026-12-30_001.jpg))
- What output or reporting should the script produce? ____ (every run assumed: A dry-run preview that writes nothing unless confirmed)
- What language and environment should the script be written in? ____ (every run assumed: Python using third-party packages such as Pillow or exifread)
- How should the result be checked? ____ (every run assumed: Write automated tests with fixture images)
- What must stay untouched? ____ (every run assumed: File contents and image data (rename only, never re-encode))
```

New calls: 0, answers reused from earlier: 6, cost $0.0000.
