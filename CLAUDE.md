# Frame-Extraction-Plugin

Plugin `frame-extraction` (public). Release tier: **small** (tags `v1.0`, `v1.1`, ...).

- `scripts/ffx.py`: ffmpeg modes (keyframes, scenes, lookup, crop-rect, stamp, contact-sheet). Standard library only; keep it that way.
- `scripts/vfe.sh`: wrapper for the sibling tool Video Frame Extractor (repo danielrosehill/Video-Frame-Extractor), which owns interval/at extraction and the GUI. Don't duplicate its modes here; drive its CLI.
- The manifest schema is owned by Video Frame Extractor `docs/manifest.md`. Write the same keys; extra keys are fine.
- Don't run heavy ML locally when adding the planned AI skills. Test on tiny synthetic clips (`ffmpeg -f lavfi -i testsrc2=...`).
