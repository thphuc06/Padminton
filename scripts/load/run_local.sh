#!/usr/bin/env bash
# TC-67 on the LOCAL stack (PA4 Section 4.2.14; NFR-01, NFR-02, NFR-06). For each Locust class:
# reset the local data, seed the NFR-01 data set through the API, then run Locust with a
# 1-minute ramp-up and a 5-minute steady state. Scenario 1 (ReadUser) uses 10 users and the
# nine Scenario 2 classes 5 users each. Output: Locust CSV and HTML reports, the per-request
# logs and summary.md in the given folder.
#
#   scripts/load/run_local.sh <output folder> [class ...]      # from the repository root
#
# Needs Docker Desktop, the local Supabase stack, the API (docker compose up) and the .env of
# the local stack. It refuses any API that is not on localhost.
set -euo pipefail

OUT=${1:?usage: run_local.sh <output folder> [class ...]}
shift
CLASSES=("$@")
if [ ${#CLASSES[@]} -eq 0 ]; then
  CLASSES=(ReadUser SoftLockUser ConfirmUser CancelUser PostUser EditUser JoinUser DecisionUser ExternalUser ConvertUser)
fi
API=${API_BASE_URL:-http://localhost:8000}
case "$API" in
  http://localhost:*|http://127.0.0.1:*) ;;
  *) echo "run_local.sh only runs against a local API, not $API" >&2; exit 1 ;;
esac
DURATION=${DURATION:-6m}
LOCUST=(uvx --from locust==2.48.0 locust)

set -a
# shellcheck disable=SC1090
eval "$(grep -E '^(TEST_PLAYER_PASSWORD|TEST_ADMIN_PASSWORD|SUPABASE_ANON_KEY|SUPABASE_URL)=' .env | sed 's/^/export /')"
set +a
mkdir -p "$OUT"

{
  echo "API: $API; Locust 2.48.0; duration $DURATION (1-minute ramp-up); started $(date -Iseconds)"
  echo "Round trip to $API/health (TR9), 10 requests:"
  for _ in $(seq 10); do curl -s -o /dev/null -w '%{time_total}\n' "$API/health"; done
} > "$OUT/environment.txt"

for class in "${CLASSES[@]}"; do
  if [ "$class" = ReadUser ]; then users=10; rate=0.1667; else users=5; rate=0.0834; fi
  echo "$(date +%H:%M:%S) $class: reset and seed"
  (
    cd src/backend
    uv run --env-file ../../.env python -m app.cli.seed reset --sql ../../supabase/seed.sql --confirm-test-data
    uv run --env-file ../../.env python ../../scripts/load/nfr01_data.py seed --manifest "$OUT/$class-manifest.json"
  ) > "$OUT/$class-seed.txt" 2>&1
  echo "$(date +%H:%M:%S) $class: $users users for $DURATION"
  NFR01_MANIFEST="$OUT/$class-manifest.json" LOAD_LOG="$OUT/$class-requests.csv" \
    "${LOCUST[@]}" -f scripts/load/locustfile.py --headless --host "$API" \
    -u "$users" -r "$rate" -t "$DURATION" --reset-stats \
    --csv "$OUT/$class" --html "$OUT/$class.html" --only-summary "$class" \
    > "$OUT/$class-locust.txt" 2>&1 || echo "$class: Locust exited with $?"
done

python scripts/load/summary.py --ramp 60 \
  --limit "GET /schedule (G-02)=1000" --limit "GET /posts (M-01)=1000" \
  $(for class in "${CLASSES[@]}"; do echo "$OUT/$class-requests.csv"; done) > "$OUT/summary.md"
echo "$(date +%H:%M:%S) done: $OUT/summary.md"
