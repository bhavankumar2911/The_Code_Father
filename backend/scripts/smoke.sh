#!/usr/bin/env bash
# Hit every endpoint of a running API. Usage: ./backend/scripts/smoke.sh [base_url]
set -euo pipefail
BASE="${1:-http://localhost:8000}"
D="2026-11-28"
for path in /health /settings /media "/context?date=$D" /context/calendar /context/news /context/sales /context/menu /context/trends "/suggestions?date=$D" /posts /comments; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "$BASE$path")
  printf "%s  %s\n" "$code" "$path"
  [[ "$code" == "200" ]] || { echo "FAILED: $path"; exit 1; }
done
echo "Smoke test passed."
