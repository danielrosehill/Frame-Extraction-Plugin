---
name: extract-scenes
description: Extract one frame per scene or shot change in a video (ffmpeg scene detection), with threshold, minimum gap and manifest
---

# Extract a frame per scene change

Saves the first frame of the video and every frame where the picture changes sharply: cuts, shot changes, a camera swinging to a new view. This is the best naive way to summarise edited footage for an AI tool.

## Inputs

- `VIDEO` (required).
- `--threshold` (0 to 1, default `0.3`). Lower catches more changes; 0.1 to 0.2 suits continuous single-shot footage, 0.4 or more suits hard cuts only.
- `--min-gap S`: minimum seconds between saved frames, which suppresses bursts during fast motion.
- Optional: `--start`/`--end`, `--format png|jpg` and `--out DIR`.

## Steps

1. Run:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ffx.py" scenes "VIDEO" [--threshold 0.3] [--min-gap 1]
   ```
2. If the result has 1 to 2 frames for a long clip, rerun with a lower threshold. If it has hundreds, raise the threshold or add `--min-gap`. Report the final settings.
3. Report `count` and `out_dir`.

## Output

`<video dir>/<video stem>_frames/scenes/` with a shared-schema `manifest.json` (`params.value` = threshold).

## Notes

- This decodes the whole video, at roughly real time or faster for HD on a modest CPU.
- Frame numbers are exact (presentation-order index from container timestamps).
