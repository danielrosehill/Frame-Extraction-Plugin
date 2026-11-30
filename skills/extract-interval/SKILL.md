---
name: extract-interval
description: Extract video frames at an interval - every Nth frame, every N seconds, N evenly spaced or N random - into a subfolder with manifest
---

# Extract frames at an interval

Naive sampling: every Nth frame, every N seconds, a fixed count spread evenly, or a random (seeded, reproducible) sample. Good for giving an AI tool a video's gist without sending the whole file.

Runs the headless CLI of [Video Frame Extractor](https://github.com/danielrosehill/Video-Frame-Extractor) (`frame-extract batch`) through `scripts/vfe.sh`, so the result matches what the desktop GUI would save.

## Inputs

- `VIDEO` (required): path to the video file.
- Mode and value: work these out from the user's wording.
  - "every 10th frame" → `every_n_frames` with value `10`
  - "a frame every 2 seconds" → `every_n_seconds` with value `2`
  - "20 frames across the video" → `evenly_spaced` with value `20`
  - "15 random frames" → `random` with value `15`
- Optional: a frame range (`--start F --end F`, frame numbers, inclusive), `--format png|jpg|tiff` (default png; use jpg when the frames are going to an AI tool or the count is large), `--seed S` for random mode, and `--out DIR`.

## Steps

1. If the user gave a range in time rather than frames, convert each end with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ffx.py" lookup VIDEO --time T` and use the returned `frame_number`.
2. Run:
   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/vfe.sh" cli batch "VIDEO" --mode MODE --value N [--start F --end F] [--seed S] [--format jpg] [--out DIR]
   ```
3. Report the output folder and the frame count from the JSON it prints. If the frames are for the agent's own use, view a few or build a `contact-sheet` rather than opening every one.

## Output

By default `<video dir>/<video stem>_frames/<mode>/`, holding files named `<stem>_f<frame>_t<HH-MM-SS.mmm>.<ext>` and a `manifest.json` (source SHA-256, fps, size, extraction date, params, per-frame number, timestamp and SHA-256). Running the same mode again into the same folder appends to it.

## Notes

- On first use `vfe.sh` fetches the tool with `uvx`, a one-off download of PySide6 and OpenCV. Set `VFE_DIR` to use a local clone, or install it permanently with `uv tool install git+https://github.com/danielrosehill/Video-Frame-Extractor`.
- Frame numbers here come from the average fps. For variable-frame-rate phone video, check any frame that matters as evidence with `extract-at`'s exact lookup.
