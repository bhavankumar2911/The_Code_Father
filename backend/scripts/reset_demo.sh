#!/usr/bin/env bash
# Wipe the local DB and generated media for a clean demo run. Owner: Team A.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -f data/app.db
find data/media -type f ! -name .gitkeep -delete
echo "Demo state reset. Start the API to recreate the DB."
