#!/usr/bin/env bash
# Run Video Frame Extractor (https://github.com/danielrosehill/Video-Frame-Extractor).
#   vfe.sh cli <frame-extract args...>       headless CLI, prints JSON
#   vfe.sh gui [VIDEO] [--out DIR] [--at T]   desktop GUI
# Resolution order:
#   1. VFE_DIR set      -> uv run --project "$VFE_DIR" <cmd>   (local clone)
#   2. command on PATH  -> run it                                 (uv tool install)
#   3. otherwise        -> uvx --from git+https://...@${VFE_REF:-main} <cmd>
set -euo pipefail

mode="${1:-}"; shift || true
case "$mode" in
  cli) cmd=frame-extract ;;
  gui) cmd=video-frame-extractor ;;
  *) echo "usage: vfe.sh cli|gui [args...]" >&2; exit 2 ;;
esac

if [[ -n "${VFE_DIR:-}" ]]; then
  exec uv run --quiet --project "$VFE_DIR" "$cmd" "$@"
fi
if command -v "$cmd" >/dev/null 2>&1; then
  exec "$cmd" "$@"
fi
if ! command -v uvx >/dev/null 2>&1; then
  echo "vfe.sh: neither $cmd nor uvx found. Install uv (https://docs.astral.sh/uv/) or run:" >&2
  echo "  uv tool install git+https://github.com/danielrosehill/Video-Frame-Extractor" >&2
  exit 127
fi
exec uvx --quiet --from "git+https://github.com/danielrosehill/Video-Frame-Extractor@${VFE_REF:-main}" "$cmd" "$@"
