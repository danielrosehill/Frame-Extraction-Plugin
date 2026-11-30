# Frame Extraction

Pull still frames out of video on Linux: naive sampling, cropping, keyframes, scene changes, exact frames for forensic review, provenance watermarks, contact sheets for AI tools, and a desktop GUI viewer.

Every mode writes to `<video dir>/<video stem>_frames/<mode>/` with a `manifest.json` (source path and SHA-256, fps, size, extraction date, params, and per frame: file, frame number, timestamp, timecode, SHA-256). Frame files are named `<stem>_f<frame>_t<HH-MM-SS.mmm>.<ext>`. The schema is shared with [Video Frame Extractor](https://github.com/danielrosehill/Video-Frame-Extractor) ([docs/manifest.md](https://github.com/danielrosehill/Video-Frame-Extractor/blob/main/docs/manifest.md)), so folders made by either can be stamped or tiled by the other.

## Skills

| Skill | Does | Engine |
|---|---|---|
| `extract-interval` | Every Nth frame, every N seconds, N evenly spaced, N random (seeded) | Video Frame Extractor CLI |
| `extract-at` | Exact frame at a time or frame number, frame ↔ time lookup | Video Frame Extractor CLI + `ffx.py lookup` |
| `crop-frame` | Frame cropped to a rectangle or aspect ratio (16:9, 9:16, 1:1, 4:5 …) | Video Frame Extractor CLI `--crop` + `ffx.py crop-rect` |
| `extract-keyframes` | Keyframes (I-frames) only, no full decode | `ffx.py` (ffmpeg) |
| `extract-scenes` | First frame of each scene / shot change | `ffx.py` (ffmpeg scene score) |
| `stamp-frames` | Burn source name, frame number, timecode, extraction date, source hash onto copies | `ffx.py` (ffmpeg drawtext) |
| `contact-sheet` | Labelled grid image(s) of a folder's frames | `ffx.py` (ffmpeg tile) |
| `frame-viewer` | Open the Video Frame Extractor desktop GUI (scrub, zoom, step, save) | Video Frame Extractor GUI |

## Requirements

- Ubuntu or another Linux distribution, with `ffmpeg` and `ffprobe` (`sudo apt install ffmpeg`) and Python 3.10+ (`ffx.py` uses the standard library only).
- [uv](https://docs.astral.sh/uv/) for the Video Frame Extractor skills. `scripts/vfe.sh` looks for the tool in this order:
  1. `VFE_DIR=<local clone>`: `uv run --project` in that clone
  2. `frame-extract` / `video-frame-extractor` on `PATH` (APT package `video-frame-extractor`, or `uv tool install git+https://github.com/danielrosehill/Video-Frame-Extractor`)
  3. `uvx --from git+https://github.com/danielrosehill/Video-Frame-Extractor@${VFE_REF:-main}`, a one-off download of PySide6 and OpenCV

## Scripts

```bash
python3 scripts/ffx.py keyframes VIDEO [--start T --end T --format png|jpg --out DIR]
python3 scripts/ffx.py scenes VIDEO [--threshold 0.3 --min-gap S ...]
python3 scripts/ffx.py lookup VIDEO (--frame N | --time T)
python3 scripts/ffx.py crop-rect [VIDEO | --size WxH] --aspect 9:16 [--scale 0.6 --center X,Y]
python3 scripts/ffx.py stamp FOLDER [--fields source,frame,date,sha --position bottom-left --scale 40 --out DIR]
python3 scripts/ffx.py contact-sheet FOLDER [--cols 4 --rows R --width 1600 --max N --no-labels --out FILE]
bash scripts/vfe.sh cli (info|at|batch) ...      # Video Frame Extractor headless CLI
bash scripts/vfe.sh gui [VIDEO] [--at T|fN]      # Video Frame Extractor GUI
```

All print JSON.

## How frame numbers are computed

- `ffx.py` (keyframes, scenes, lookup): a frame's number is its index in presentation order, taken from the container's video packet timestamps (`ffprobe -show_packets`, discarded packets dropped, sorted by pts). Extracted frames are matched to it through ffmpeg `showinfo` pts with `-copyts`. This is exact for variable frame rate too. `timestamp_s` is the pts relative to the first frame.
- Video Frame Extractor (interval, at): `timestamp_s = frame_number / average fps`. That is exact for constant frame rate, but can be a few frames off on variable-frame-rate phone video. `ffx.py lookup` reports the difference as `variable_frame_rate_offset_frames`.

Tested 2026-11-30 with ffmpeg 8.0.1 (Ubuntu) on a synthetic 25 fps H.264 clip (GOP 50, hard cut at 6.000 s): keyframes landed on frames 0/50/100/150/200, the scene cut was detected at frame 150, and the burned-in source timecode matched every label.

## Known quirk

ffmpeg 8.0 `drawtext` draws a stray glyph at each newline of a multi-line `textfile`, so `stamp` draws one `drawtext` per line.

## Roadmap

AI-driven selection (frames containing an object via YOLO / open-vocabulary detection, CLIP text search, vision-LLM yes/no filtering) and motion-triggered extraction are planned for a later release.

## Installation

```bash
claude plugins marketplace add danielrosehill/Claude-Code-Plugins
claude plugins install frame-extraction@danielrosehill
```

## License

MIT
