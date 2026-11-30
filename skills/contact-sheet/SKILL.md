---
name: contact-sheet
description: Tile a folder of extracted video frames into labelled grid image(s) - one compact image to give an AI the gist of a video
---

# Contact sheet

Combines a frames folder into one or a few grid images, each tile labelled with frame number and timecode. One sheet costs far fewer tokens than many separate frames when giving a video's gist to an AI tool, and it also makes a quick visual index for a person.

## Inputs

- `FOLDER` (required): any frames folder (manifest optional).
- `--cols` (default 4), `--rows` (default: fit, at most 6 per sheet), `--width` (sheet width in px, default 1600, which suits vision models).
- `--max N`: thin the frames evenly to at most N first.
- `--no-labels` and `--out FILE` (default `<FOLDER>/contact_sheet.jpg`; several sheets get `_01`, `_02`, ...).

## Steps

1. Run:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ffx.py" contact-sheet "FOLDER" [--cols 4] [--max 24]
   ```
2. If the sheet is for the agent itself, open it with the Read tool. For more detail on one tile, open that single frame.

## Output

JPEG sheet(s) inside the folder (or at `--out`). The frames themselves are untouched.
