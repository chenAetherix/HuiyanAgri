#!/usr/bin/env bash
# ZCode Sites static site start script.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

# Site files sit next to this script; index.html at stage root answers / directly.
SITE_DIR=.
export SPA_FALLBACK=0

export PORT="${PORT:-3000}"
exec node static-server.mjs "$SITE_DIR"
