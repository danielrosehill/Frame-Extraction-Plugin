---
name: stamp-frames
description: Burn a watermark onto extracted frames - source file name, frame number, timecode, extraction date, source hash - originals kept
---

# Stamp frames with their provenance

Writes copies of a folder's frames with a text overlay identifying where each came from. Use it when frames will be shared, filed as evidence or handed to someone who won't have the video.

## Inputs

- `FOLDER` (required): a frames folder made by this plugin or by Video Frame Extractor. Its `manifest.json` supplies the metadata. Without a manifest, frame number and time are read from file names of the form `_f<frame>_t<HH-MM-SS.mmm>`.
- `--fields`: comma list, in order, of `source` (file name), `frame` (number and timecode), `time` (timecode only), `date` (extraction date, UTC), `sha` (first 16 hex digits of the source SHA-256) and `file`. Default `source,frame,date`; add `sha` for forensic use.
- `--position`: `bottom-left` (default), `bottom-right`, `top-left` or `top-right`.
- `--scale`: font size = image height / scale (default 40; smaller means bigger text).
- `--out DIR`: default `<FOLDER>/stamped/`.

## Steps

1. Run:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ffx.py" stamp "FOLDER" [--fields source,frame,date,sha] [--position bottom-right]
   ```
2. Open one stamped frame to check the text is legible and doesn't cover the region of interest. If it does, rerun with another `--position`.
3. Report the output folder.

## Output

Stamped copies with the same file names in `<FOLDER>/stamped/`, plus a `manifest.json` whose frame `sha256` values are of the stamped copies and whose `stamped` block records fields, position and date. The originals are never modified.
