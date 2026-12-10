#!/usr/bin/env bash
# End-to-end smoke test against a running stack (default: docker compose on :3000).
# Goes through the web app's /api proxy exactly like a browser: demo login → seeded report →
# sample viva prepared by the background worker → first question → instructor cohort + CSV.
set -euo pipefail
BASE="${1:-http://localhost:3000}"
JAR="$(mktemp)"; trap 'rm -f "$JAR"' EXIT
json() { python3 -c "import sys,json; d=json.load(sys.stdin); print($1)"; }
step() { printf '→ %s\n' "$*"; }

step "landing page"
curl -fsS -o /dev/null "$BASE/"
step "demo login (student)"
curl -fsS -c "$JAR" -H 'content-type: application/json' -d '{"role":"student"}' "$BASE/api/v1/auth/demo" > /dev/null
step "seeded report VIVA-DEMO-01"
score=$(curl -fsS -b "$JAR" "$BASE/api/v1/vivas/VIVA-DEMO-01/report" | json 'd["total_score"]')
[ "$score" = "10" ] || { echo "expected 10/16, got $score"; exit 1; }
step "sample viva (prepare_viva job)"
sample=$(curl -fsS -b "$JAR" -X POST "$BASE/api/v1/vivas/sample-report")
body=$(echo "$sample" | json 'json.dumps({"repo_url": d["repo_url"], "mode": "exam", "report_document_id": d["report_document_id"]})')
started=$(curl -fsS -b "$JAR" -H 'content-type: application/json' -d "$body" "$BASE/api/v1/vivas")
viva=$(echo "$started" | json 'd["viva_id"]'); job=$(echo "$started" | json 'd["job_id"]')
for _ in $(seq 1 60); do
  status=$(curl -fsS -b "$JAR" "$BASE/api/v1/jobs/$job" | json 'd["status"]')
  [ "$status" = "succeeded" ] && break
  [ "$status" = "failed" ] && { echo "prepare_viva failed"; exit 1; }
  sleep 1
done
[ "$status" = "succeeded" ] || { echo "prepare_viva still $status after 60 s"; exit 1; }
step "start viva"
ordinal=$(curl -fsS -b "$JAR" -X POST "$BASE/api/v1/vivas/$viva/start" | json 'd["question"]["ordinal"]')
[ "$ordinal" = "1" ] || { echo "expected question 1, got $ordinal"; exit 1; }
step "instructor cohort + CSV export"
curl -fsS -c "$JAR" -H 'content-type: application/json' -d '{"role":"instructor"}' "$BASE/api/v1/auth/demo" > /dev/null
done_count=$(curl -fsS -b "$JAR" "$BASE/api/v1/cohort" | json 'd["stats"]["completed"]')
[ "$done_count" -ge 6 ] || { echo "expected ≥ 6 completed vivas in the cohort, got $done_count"; exit 1; }
curl -fsS -b "$JAR" "$BASE/api/v1/cohort.csv" | head -1 | grep -q '^student,viva_code' || { echo "bad cohort.csv"; exit 1; }
echo "✔ smoke test passed against $BASE"
