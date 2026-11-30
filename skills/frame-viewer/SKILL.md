---
name: frame-viewer
description: Open a video in the Video Frame Extractor desktop GUI to scrub, zoom, step frame by frame and save frames by hand
---

# Frame viewer (desktop GUI)

Opens [Video Frame Extractor](https://github.com/danielrosehill/Video-Frame-Extractor), a PySide6 desktop app for Linux, so the user can scrub, zoom and magnify, step one frame at a time, and save single frames or run batch extractions by hand. It writes the same folders and `manifest.json` as the other skills in this plugin.

## Inputs

- `VIDEO` (optional): the file to open.
- `--at T` (optional): start position as `HH:MM:SS.mmm`, seconds, or `f<frame>` (e.g. `f2048`).
- `--out DIR` (optional): output folder for saves.

## Steps

1. Launch it in the background so the session isn't blocked:
   ```bash
   nohup bash "${CLAUDE_PLUGIN_ROOT}/scripts/vfe.sh" gui "VIDEO" [--at f2048] >/dev/null 2>&1 &
   ```
2. Tell the user it is open, and where saves will go (`<video dir>/<video stem>_frames/manual/` by default).
3. When they are done, any of the other skills can act on that folder: `stamp-frames`, `contact-sheet`.

## Notes

- Needs a graphical session (X11 or Wayland). On first run `uvx` downloads PySide6 and OpenCV, so allow a minute.
- `VFE_DIR=<clone>` uses a local checkout instead. `VFE_REF=<tag|commit>` pins the version fetched from GitHub.
