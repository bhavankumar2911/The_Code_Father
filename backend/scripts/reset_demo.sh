#!/usr/bin/env bash
# Wipe the local DB and generated media for a clean demo run. Owner: Team A.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -f data/app.db
find data/media -type f ! -name .gitkeep -delete
# Recreate the DB and seed the demo photo library + menu_photos mapping.
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
"$PY" scripts/seed_photos.py
echo "Demo state reset and photos seeded."
