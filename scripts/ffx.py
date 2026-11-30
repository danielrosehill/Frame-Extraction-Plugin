#!/usr/bin/env python3
"""ffmpeg-based frame extraction for the frame-extraction plugin. Standard library only.

Subcommands (all print JSON to stdout):
  keyframes VIDEO       save every keyframe (I-frame); fast, no full decode
  scenes VIDEO          save the first frame of each scene / shot change
  lookup VIDEO          exact frame number <-> presentation time (VFR-safe)
  crop-rect VIDEO       x,y,w,h for an aspect ratio, to pass to frame-extract --crop
  stamp FOLDER          burn source / frame / time / extraction date into copies of the frames
  contact-sheet FOLDER  tile the frames of a folder into labelled grid image(s)

Output folders and manifest.json follow the shared schema of Video Frame Extractor
(https://github.com/danielrosehill/Video-Frame-Extractor/blob/main/docs/manifest.md).

Frame numbers are exact: they are the index of the frame in presentation order, taken from the
container's packet timestamps (ffprobe -show_packets sorted by pts), not pts * average fps.
"""
from __future__ import annotations

import argparse
import bisect
import datetime as dt
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = "frame-extraction-plugin"
TOOL_VERSION = "1.0"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}
NAME_RE = re.compile(r"_f(\d+)_t(\d\d)-(\d\d)-(\d\d(?:\.\d+)?)(?:_crop(\d+)-(\d+)-(\d+)x(\d+))?\.[^.]+$")


# ---------------------------------------------------------------- helpers

def die(msg: str, code: int = 1) -> None:
    print(json.dumps({"ok": False, "error": msg}), file=sys.stdout)
    sys.exit(code)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        die(f"{cmd[0]} failed ({p.returncode}): {p.stderr.strip()[-1500:]}")
    return p


def need(*tools: str) -> None:
    for t in tools:
        if not shutil.which(t):
            die(f"{t} not found on PATH (Ubuntu: sudo apt install ffmpeg)")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def timecode(t: float) -> str:
    ms = int(round(max(t, 0.0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def parse_time(s: str) -> float:
    s = s.strip()
    if ":" not in s:
        return float(s)
    parts = [float(x) for x in s.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def frame_filename(stem: str, n: int, t: float, fmt: str) -> str:
    return f"{stem}_f{n:07d}_t{timecode(t).replace(':', '-')}.{fmt}"


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


# ---------------------------------------------------------------- probing

def probe(video: Path) -> dict:
    out = json.loads(run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate,nb_frames:stream_side_data=rotation",
        "-show_entries", "format=duration,start_time",
        "-of", "json", str(video)]).stdout)
    if not out.get("streams"):
        die(f"no video stream in {video}")
    st, fm = out["streams"][0], out.get("format", {})
    num, _, den = st.get("avg_frame_rate", "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    w, h = int(st["width"]), int(st["height"])
    rot = 0
    for sd in st.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    if abs(rot) % 180 == 90:
        w, h = h, w
    return {"fps": fps, "width": w, "height": h,
            "duration": float(fm.get("duration") or 0),
            "start_time": float(fm.get("start_time") or 0)}


def pts_table(video: Path) -> tuple[list[float], list[bool]]:
    """Presentation-ordered packet pts (seconds) and keyframe flags. Index = frame number."""
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
               "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", str(video)]).stdout
    rows = []
    for line in out.splitlines():
        pts, _, flags = line.partition(",")
        if not pts or pts == "N/A" or "D" in flags:
            continue
        rows.append((float(pts), "K" in flags))
    rows.sort()
    if not rows:
        die("ffprobe returned no packet timestamps")
    return [r[0] for r in rows], [r[1] for r in rows]


def nearest(pts: list[float], t: float) -> int:
    i = bisect.bisect_left(pts, t)
    if i <= 0:
        return 0
    if i >= len(pts):
        return len(pts) - 1
    return i if pts[i] - t < t - pts[i - 1] else i - 1


# ---------------------------------------------------------------- manifest

def source_block(video: Path, info: dict, n_frames: int) -> dict:
    return {
        "tool": TOOL, "tool_version": TOOL_VERSION,
        "source_path": str(video.resolve()),
        "source_sha256": sha256(video),
        "source_size_bytes": video.stat().st_size,
        "source_fps": round(info["fps"], 6),
        "source_frame_count": n_frames,
        "source_width": info["width"], "source_height": info["height"],
    }


def write_manifest(folder: Path, manifest: dict) -> Path:
    """Same rule as Video Frame Extractor: same source_path + mode appends (re-saved frames replace)."""
    path = folder / "manifest.json"
    if path.exists():
        try:
            old = json.loads(path.read_text())
        except json.JSONDecodeError:
            old = {}
        if old.get("source_path") == manifest.get("source_path") and old.get("mode") == manifest.get("mode"):
            merged = {f["frame_number"]: f for f in old.get("frames", [])}
            merged.update({f["frame_number"]: f for f in manifest["frames"]})
            manifest["frames"] = [merged[k] for k in sorted(merged)]
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return path


def load_frames(folder: Path) -> tuple[dict | None, list[dict]]:
    """Frames of a folder: from manifest.json if present, else from image file names."""
    mpath = folder / "manifest.json"
    if mpath.exists():
        m = json.loads(mpath.read_text())
        frames = [dict(f) for f in m.get("frames", []) if (folder / f["file"]).exists()]
        return m, frames
    frames = []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in IMAGE_EXT:
            continue
        f = {"file": p.name}
        mm = NAME_RE.search(p.name)
        if mm:
            f["frame_number"] = int(mm.group(1))
            f["timestamp_s"] = int(mm.group(2)) * 3600 + int(mm.group(3)) * 60 + float(mm.group(4))
            f["timecode"] = timecode(f["timestamp_s"])
            if mm.group(5):
                f["crop"] = dict(zip("xywh", (int(mm.group(i)) for i in range(5, 9))))
        frames.append(f)
    return None, frames


# ---------------------------------------------------------------- extraction core

def extract_selected(video: Path, out_dir: Path, mode: str, params: dict, vfilter: str,
                     pre_input: list[str], fmt: str) -> dict:
    info = probe(video)
    pts, key = pts_table(video)
    t0 = pts[0]
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = video.stem
    with tempfile.TemporaryDirectory(prefix="ffx-") as tmp:
        tmpd = Path(tmp)
        cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "info", "-copyts", *pre_input,
               "-i", str(video), "-map", "0:v:0", "-vf", f"{vfilter},showinfo",
               "-fps_mode", "passthrough"]
        if fmt == "jpg":
            cmd += ["-q:v", "2"]
        cmd.append(str(tmpd / f"%08d.{fmt}"))
        p = run(cmd)
        times = [float(m.group(1)) for m in
                 re.finditer(r"Parsed_showinfo.*?\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:\s*(-?[\d.]+)", p.stderr)]
        files = sorted(tmpd.glob(f"*.{fmt}"))
        if len(times) != len(files):
            die(f"internal: {len(files)} frames written but {len(times)} timestamps parsed")
        frames = []
        for f, t in zip(files, times):
            n = nearest(pts, t)
            ts = pts[n] - t0
            name = frame_filename(stem, n, ts, fmt)
            shutil.move(str(f), out_dir / name)
            entry = {"file": name, "frame_number": n, "timestamp_s": round(ts, 6),
                     "timecode": timecode(ts), "sha256": sha256(out_dir / name)}
            if mode == "keyframes":
                entry["is_keyframe"] = key[n]
            frames.append(entry)
    manifest = source_block(video, info, len(pts))
    manifest.update({"extraction_date": now_iso(), "mode": mode, "params": params,
                     "frame_numbering": "presentation-order index from container pts (exact)",
                     "frames": frames})
    mpath = write_manifest(out_dir, manifest)
    return {"ok": True, "mode": mode, "out_dir": str(out_dir), "manifest": str(mpath),
            "count": len(frames), "frames": [f["file"] for f in frames][:50],
            "truncated": len(frames) > 50}


def range_expr(video: Path, start: str | None, end: str | None) -> tuple[str, dict]:
    """Select-expression clause for a time range (seconds relative to the first frame)."""
    if start is None and end is None:
        return "1", {}
    pts, _ = pts_table(video)
    t0 = pts[0]
    s = parse_time(start) if start is not None else 0.0
    e = parse_time(end) if end is not None else pts[-1] - t0
    return (f"between(t\\,{t0 + s - 1e-4:.6f}\\,{t0 + e + 1e-4:.6f})",
            {"start_frame": nearest(pts, t0 + s), "end_frame": nearest(pts, t0 + e)})


def default_out(video: Path, mode: str) -> Path:
    return video.resolve().parent / f"{video.stem}_frames" / mode


def check_video(path: str) -> Path:
    v = Path(path)
    if not v.is_file():
        die(f"video not found: {path}")
    need("ffmpeg", "ffprobe")
    return v


# ---------------------------------------------------------------- subcommands

def cmd_keyframes(a) -> dict:
    v = check_video(a.video)
    rng, rparams = range_expr(v, a.start, a.end)
    params = {"value": None, "format": a.format, **rparams}
    return extract_selected(v, Path(a.out) if a.out else default_out(v, "keyframes"), "keyframes",
                            params, f"select='{rng}'", ["-skip_frame", "nokey"], a.format)


def cmd_scenes(a) -> dict:
    v = check_video(a.video)
    rng, rparams = range_expr(v, a.start, a.end)
    gap = f"*gte(t-prev_selected_t\\,{a.min_gap})" if a.min_gap > 0 else ""
    expr = f"{rng}*(isnan(prev_selected_t)+gt(scene\\,{a.threshold}){gap})"
    params = {"value": a.threshold, "min_gap_s": a.min_gap, "format": a.format, **rparams}
    return extract_selected(v, Path(a.out) if a.out else default_out(v, "scenes"), "scenes",
                            params, f"select='{expr}'", [], a.format)


def cmd_crop_rect(a) -> dict:
    """Largest rect of an aspect ratio (times --scale) around a centre point, clamped inside the frame."""
    if a.size:
        W, H = (int(x) for x in a.size.lower().split("x"))
    else:
        info = probe(check_video(a.video))
        W, H = info["width"], info["height"]
    aw, _, ah = a.aspect.partition(":")
    ratio = float(aw) / float(ah)
    w, h = (W, W / ratio) if W / H < ratio else (H * ratio, H)
    w, h = max(2, int(w * a.scale)) // 2 * 2, max(2, int(h * a.scale)) // 2 * 2
    cx, cy = (float(v) for v in a.center.split(",")) if a.center else (W / 2, H / 2)
    x = int(min(max(cx - w / 2, 0), W - w))
    y = int(min(max(cy - h / 2, 0), H - h))
    return {"ok": True, "frame_size": f"{W}x{H}", "aspect": a.aspect, "x": x, "y": y, "w": w, "h": h,
            "crop_arg": f"{x},{y},{w},{h}"}


def cmd_lookup(a) -> dict:
    v = check_video(a.video)
    info = probe(v)
    pts, key = pts_table(v)
    t0 = pts[0]
    if a.frame is not None:
        if not 0 <= a.frame < len(pts):
            die(f"frame {a.frame} out of range 0..{len(pts) - 1}")
        n = a.frame
    else:
        n = nearest(pts, t0 + parse_time(a.time))
    ts = pts[n] - t0
    prev_k = max((i for i in range(n + 1) if key[i]), default=None)
    return {"ok": True, "frame_number": n, "timestamp_s": round(ts, 6), "timecode": timecode(ts),
            "container_pts_s": pts[n], "is_keyframe": key[n], "previous_keyframe": prev_k,
            "frame_count": len(pts), "avg_fps": round(info["fps"], 6),
            "avg_fps_estimate": {"frame_number": int(round(ts * info["fps"])) if info["fps"] else None,
                                 "timestamp_s": round(n / info["fps"], 6) if info["fps"] else None},
            "variable_frame_rate_offset_frames":
                (int(round(ts * info["fps"])) - n) if info["fps"] else None}


def stamp_lines(m: dict | None, f: dict, fields: list[str], folder: Path) -> list[str]:
    lines = []
    src = Path(m["source_path"]).name if m and m.get("source_path") else None
    for fld in fields:
        if fld == "source" and src:
            lines.append(src)
        elif fld == "frame" and "frame_number" in f:
            lines.append(f"frame {f['frame_number']}  {f.get('timecode', '')}".rstrip())
            if f.get("crop"):
                c = f["crop"]
                lines.append(f"crop {c['x']},{c['y']} {c['w']}x{c['h']}")
        elif fld == "time" and "frame_number" not in f and "timecode" in f:
            lines.append(f["timecode"])
        elif fld == "date" and m and m.get("extraction_date"):
            lines.append("extracted " + m["extraction_date"].replace("T", " ").replace("+00:00", " UTC"))
        elif fld == "sha" and m and m.get("source_sha256"):
            lines.append("src sha256 " + m["source_sha256"][:16])
        elif fld == "file":
            lines.append(f["file"])
    return lines or [f["file"]]


POSITIONS = ["bottom-left", "bottom-right", "top-left", "top-right"]


def image_size(path: Path) -> tuple[int, int]:
    out = run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height",
               "-of", "csv=p=0", str(path)]).stdout.strip().split(",")
    return int(out[0]), int(out[1])


def cmd_stamp(a) -> dict:
    need("ffmpeg")
    folder = Path(a.folder)
    if not folder.is_dir():
        die(f"folder not found: {a.folder}")
    m, frames = load_frames(folder)
    if not frames:
        die(f"no frames in {folder}")
    out = Path(a.out) if a.out else folder / "stamped"
    out.mkdir(parents=True, exist_ok=True)
    fields = [x.strip() for x in a.fields.split(",") if x.strip()]
    top = a.position.startswith("top")
    xexpr = "x=16" if a.position.endswith("left") else "x=w-tw-16"
    with tempfile.TemporaryDirectory(prefix="ffx-") as tmp:
        for f in frames:
            src, dst = folder / f["file"], out / f["file"]
            _, img_h = image_size(src)
            fs = max(14, img_h // a.scale)
            step = int(fs * 1.5)
            lines = stamp_lines(m, f, fields, folder)
            # One drawtext per line: a multi-line textfile renders a stray glyph at each newline (ffmpeg 8.0).
            parts = []
            for i, line in enumerate(lines):
                txt = Path(tmp) / f"l{i}.txt"
                txt.write_text(line)
                y = 12 + i * step if top else f"h-{12 + (len(lines) - i) * step}"
                parts.append(f"drawtext=textfile={txt}:expansion=none:fontcolor=white:fontsize={fs}:"
                             f"box=1:boxcolor=black@0.6:boxborderw=6:{xexpr}:y={y}")
            vf = ",".join(parts)
            cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", str(src),
                   "-vf", vf, "-frames:v", "1", "-update", "1"]
            if dst.suffix.lower() in {".jpg", ".jpeg"}:
                cmd += ["-q:v", "2"]
            run(cmd + [str(dst)])
            f["sha256"] = sha256(dst)
    if m:
        sm = dict(m)
        sm["frames"] = frames
        sm["stamped"] = {"from_folder": str(folder.resolve()), "fields": fields,
                         "position": a.position, "stamp_date": now_iso(),
                         "tool": TOOL, "tool_version": TOOL_VERSION,
                         "note": "frames sha256 are of the stamped copies; originals unchanged"}
        (out / "manifest.json").write_text(json.dumps(sm, indent=2) + "\n")
    return {"ok": True, "out_dir": str(out), "count": len(frames), "fields": fields}


def cmd_contact_sheet(a) -> dict:
    need("ffmpeg")
    folder = Path(a.folder)
    if not folder.is_dir():
        die(f"folder not found: {a.folder}")
    m, frames = load_frames(folder)
    if not frames:
        die(f"no frames in {folder}")
    if a.max and len(frames) > a.max:  # evenly thin to the cap
        step = len(frames) / a.max
        frames = [frames[int(i * step)] for i in range(a.max)]
    cols = a.cols
    rows = a.rows or min(math.ceil(len(frames) / cols), 6)
    per = cols * rows
    tile_w = a.width // cols
    out_base = Path(a.out) if a.out else folder / "contact_sheet.jpg"
    sheets = []
    with tempfile.TemporaryDirectory(prefix="ffx-") as tmp:
        tmpd = Path(tmp)
        txt = tmpd / "label.txt"
        for i, f in enumerate(frames):
            label = (f"f{f['frame_number']}  {f.get('timecode', '')}".strip()
                     if "frame_number" in f else f["file"])
            vf = f"scale={tile_w}:-2"
            if not a.no_labels:
                txt.write_text(label)
                vf += (f",drawtext=textfile={txt}:expansion=none:fontcolor=white:"
                       f"fontsize=max(12\\,h/14):box=1:boxcolor=black@0.6:boxborderw=4:x=6:y=h-th-6")
            run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
                 "-i", str(folder / f["file"]), "-vf", vf, "-frames:v", "1", "-update", "1",
                 str(tmpd / f"{i:06d}.png")])
        n_sheets = math.ceil(len(frames) / per)
        for s in range(n_sheets):
            chunk = min(per, len(frames) - s * per)
            r = math.ceil(chunk / cols) if s == n_sheets - 1 else rows
            dst = out_base if n_sheets == 1 else out_base.with_name(f"{out_base.stem}_{s + 1:02d}{out_base.suffix}")
            cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
                   "-start_number", str(s * per), "-i", str(tmpd / "%06d.png"),
                   "-vf", f"trim=end_frame={chunk},tile={cols}x{r}:padding=4:margin=4:color=white",
                   "-frames:v", "1", "-update", "1"]
            if dst.suffix.lower() in {".jpg", ".jpeg"}:
                cmd += ["-q:v", "3"]
            run(cmd + [str(dst)])
            sheets.append(str(dst))
    return {"ok": True, "sheets": sheets, "frames_used": len(frames), "grid": f"{cols}x{rows}"}


# ---------------------------------------------------------------- CLI

def main() -> None:
    ap = argparse.ArgumentParser(prog="ffx.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("video")
        p.add_argument("--start", help="range start: seconds, MM:SS or HH:MM:SS.mmm")
        p.add_argument("--end", help="range end (inclusive)")
        p.add_argument("--out", help="default: <video dir>/<stem>_frames/<mode>/")
        p.add_argument("--format", choices=["png", "jpg"], default="png")

    p = sub.add_parser("keyframes", help="save every keyframe (I-frame)")
    common(p)
    p.set_defaults(fn=cmd_keyframes)

    p = sub.add_parser("scenes", help="save the first frame of each scene")
    common(p)
    p.add_argument("--threshold", type=float, default=0.3,
                   help="scene score 0-1; lower = more cuts (default 0.3)")
    p.add_argument("--min-gap", type=float, default=0.0, help="minimum seconds between saved frames")
    p.set_defaults(fn=cmd_scenes)

    p = sub.add_parser("lookup", help="frame number <-> time, exact from container timestamps")
    p.add_argument("video")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--frame", type=int)
    g.add_argument("--time")
    p.set_defaults(fn=cmd_lookup)

    p = sub.add_parser("crop-rect", help="x,y,w,h for an aspect ratio, for frame-extract --crop")
    p.add_argument("video", nargs="?", help="video to read the displayed frame size from")
    p.add_argument("--size", help="frame size WxH instead of a video")
    p.add_argument("--aspect", required=True, help="e.g. 16:9, 9:16, 1:1, 4:5")
    p.add_argument("--scale", type=float, default=1.0, help="fraction of the largest fitting rect (default 1)")
    p.add_argument("--center", help="centre point x,y in source pixels (default frame centre)")
    p.set_defaults(fn=cmd_crop_rect)

    p = sub.add_parser("stamp", help="burn metadata into copies of a folder's frames")
    p.add_argument("folder")
    p.add_argument("--fields", default="source,frame,date",
                   help="comma list of source,frame,time,date,sha,file (default source,frame,date)")
    p.add_argument("--position", choices=POSITIONS, default="bottom-left")
    p.add_argument("--scale", type=int, default=40, help="font size = image height / scale (default 40)")
    p.add_argument("--out", help="default: <folder>/stamped/")
    p.set_defaults(fn=cmd_stamp)

    p = sub.add_parser("contact-sheet", help="tile a folder's frames into grid image(s)")
    p.add_argument("folder")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--rows", type=int, help="rows per sheet (default: fit, max 6)")
    p.add_argument("--width", type=int, default=1600, help="sheet width in px (default 1600)")
    p.add_argument("--max", type=int, help="thin evenly to at most this many frames")
    p.add_argument("--no-labels", action="store_true")
    p.add_argument("--out", help="default: <folder>/contact_sheet.jpg")
    p.set_defaults(fn=cmd_contact_sheet)

    a = ap.parse_args()
    print(json.dumps(a.fn(a), indent=2))


if __name__ == "__main__":
    main()
