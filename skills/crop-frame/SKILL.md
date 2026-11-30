---
name: crop-frame
description: Save a cropped video frame at a time or frame number - by pixel rectangle or aspect ratio (16:9, 9:16, 1:1, 4:5) - with manifest
---

# Crop a frame

Saves one frame (or a batch) cropped to a region. The region can be an explicit rectangle, or an aspect ratio optionally centred on a point. Useful for isolating the part of the picture that matters (a face, a plate, a sign), or for making 9:16 / 1:1 / 4:5 stills for social posts.

Uses `frame-extract at|batch --crop` from [Video Frame Extractor](https://github.com/danielrosehill/Video-Frame-Extractor) (v1.0+) through `scripts/vfe.sh`.

## Inputs

- `VIDEO` (required).
- Which frame: `--frame N` or `--time T` (`HH:MM:SS.mmm`, `MM:SS` or seconds). For a cropped batch, the `extract-interval` options with `--crop` added.
- The region, as one of:
  - a rectangle `x,y,w,h` in source pixels (as displayed, rotation applied), or
  - an aspect ratio (`16:9`, `9:16`, `4:3`, `3:4`, `1:1`, `4:5`, `3:2`, `2:3`, `21:9`), optionally with a size (`--scale` 0 to 1 of the largest fit) and a centre point.
- Optional: `--format png|jpg|tiff` and `--out DIR`.

## Steps

1. If the user gave an aspect ratio, turn it into a rectangle:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ffx.py" crop-rect "VIDEO" --aspect 9:16 [--scale 0.6] [--center X,Y]
   ```
   Use `crop_arg` from the JSON. If the user describes a place ("the car on the left") instead of giving coordinates, first save the uncropped frame with `extract-at`, look at it, estimate the centre in source pixels (the JSON's `frame_size` gives the scale), then run `crop-rect` with `--center`.
2. Save:
   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/vfe.sh" cli at "VIDEO" --frame N --crop X,Y,W,H    # or --time T
   ```
   For many frames: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/vfe.sh" cli batch "VIDEO" --mode MODE --value V --crop X,Y,W,H`.
3. Open the saved file to confirm the region is the one wanted. If it isn't, adjust and save again; a re-save of the same frame replaces its manifest entry.

## Output

`<video dir>/<video stem>_frames/manual/` (or `<mode>/` for a batch). File names end in `_crop<x>-<y>-<w>x<h>`, and each manifest frame entry carries `"crop": {x, y, w, h}` (a batch also sets `params.crop`). The tool clamps rectangles to the frame. `stamp-frames` prints the crop on the stamp.

## Notes

- Needs Video Frame Extractor v1.0+. Older builds reject `--crop`; update with `uv tool upgrade video-frame-extractor` or the system package manager.
