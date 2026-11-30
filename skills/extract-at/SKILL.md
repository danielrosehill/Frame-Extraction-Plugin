---
name: extract-at
description: Save the exact video frame at a timestamp or frame number, and convert frame number to time (VFR-exact) for forensic review
---

# Extract a specific frame / look up frame numbers

For forensics and pinpointing moments: get the exact frame at a given time or frame number, or translate between the two.

## Inputs

- `VIDEO` (required).
- One or more targets, each either a time (`HH:MM:SS.mmm`, `MM:SS` or seconds) or a frame number.
- Optional: `--format png|jpg|tiff` (default png, which is lossless) and `--out DIR`.

## Steps

1. **Lookup only** ("what frame is 1:23.4?", "when is frame 2048?"):
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ffx.py" lookup "VIDEO" --time 1:23.4    # or --frame 2048
   ```
   This reads the container's packet timestamps, so the frame number is exact even for variable frame rate. It also returns `is_keyframe`, `previous_keyframe` and `variable_frame_rate_offset_frames`, which is how far an average-fps estimate would be off. If that offset is non-zero, say so.
2. **Save the frame(s)**: for each target run
   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/vfe.sh" cli at "VIDEO" --frame N     # or --time T
   ```
   Pass `--frame` with the exact number from step 1 when the video is variable frame rate (offset ≠ 0) or the frame matters as evidence.
3. Report the saved file path, frame number and timecode. To burn the provenance into the image, follow with `stamp-frames`.

## Output

`<video dir>/<video stem>_frames/manual/` with `manifest.json` (mode `manual`). Saving more frames into the same folder appends to the manifest.

## Notes

- `ffx.py lookup` needs only `ffprobe`. Saving uses Video Frame Extractor through `vfe.sh`; see `extract-interval` for how that gets installed.
