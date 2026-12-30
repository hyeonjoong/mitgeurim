Write a bash script `rename_photos.sh` that renames the .jpg files directly inside the folder photos/ (no subfolders, no other file types).
- New name: `YYYY-MM-DD_NNN.jpg`, where the date is the EXIF DateTimeOriginal read with exiftool, and NNN counts from 001 within each day in order of the time taken.
- Files without that EXIF field keep their name and are listed at the end.
- By default only print the planned renames. Rename only when `--apply` is given.
- Rename in place, no copies. If a target name already exists, stop before renaming anything, with exit code 1.
- With `--apply`, write old and new names to `photos/renamed.csv` so that it can be undone by hand.
