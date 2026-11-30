---
name: extract-keyframes
description: Extract only the keyframes (I-frames) of a video with ffmpeg - fast, no full decode - with exact frame numbers and manifest
---

# Extract keyframes (I-frames)

The cheapest meaningful sample of a video: the encoder's keyframes, decoded without touching the frames in between. Encoders often place keyframes at cuts, so this works as a rough scene sample too.

## Inputs

- `VIDEO` (required).
- Optional: `--start`/`--end` (seconds, `MM:SS` or `HH:MM:SS.mmm`), `--format png|jpg` and `--out DIR`.

## Steps

1. Run:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ffx.py" keyframes "VIDEO" [--start T] [--end T] [--format jpg]
   ```
2. Report `count` and `out_dir` from the JSON. If there are too many (a camera can set a keyframe every 1 to 2 s), suggest `extract-scenes` or thinning with `contact-sheet --max`.

## Output

`<video dir>/<video stem>_frames/keyframes/` with frames named `<stem>_f<frame>_t<HH-MM-SS.mmm>.<ext>` and a `manifest.json` in the shared schema (each frame also carries `is_keyframe`).

## Notes

- Needs `ffmpeg` and `ffprobe` (Ubuntu: `sudo apt install ffmpeg`).
- Frame numbers are exact: each is the frame's index in presentation order, from container timestamps.
