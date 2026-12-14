#!/usr/bin/env bash
# Smoke test: "is the app basically alive and working?" Run it after every deploy.
#
#   ./scripts/smoke_test.sh http://localhost:8080            # read-only checks (safe on production)
#   ./scripts/smoke_test.sh http://localhost:8080 --full     # also creates a test group (local/staging only)
#
# Exit code 0 = pass, 1 = fail. Jenkins uses the exit code to pass or fail the stage.
set -euo pipefail

BASE="${1:?usage: smoke_test.sh BASE_URL [--full]}"
BASE="${BASE%/}"
FULL="${2:-}"
FAILS=0

check() { # name, expected_status, method, path, [json_body]
  local name="$1" want="$2" method="$3" path="$4" body="${5:-}"
  local got
  if [[ -n "$body" ]]; then
    got=$(curl -s -o /tmp/smoke_body -w '%{http_code}' -X "$method" -H 'Content-Type: application/json' -d "$body" "$BASE$path" || echo 000)
  else
    got=$(curl -s -o /tmp/smoke_body -w '%{http_code}' -X "$method" "$BASE$path" || echo 000)
  fi
  if [[ "$got" == "$want" ]]; then
    echo "PASS  $name ($got)"
  else
    echo "FAIL  $name: wanted $want, got $got"; head -c 300 /tmp/smoke_body; echo
    FAILS=$((FAILS + 1))
  fi
}

check "home page loads"          200 GET /
check "api reports its version"  200 GET /api/version
check "unknown group is 404"     404 GET /api/groups/no-such-group
echo "      deployed: $(curl -s "$BASE/api/version" || true)"

if [[ "$FULL" == "--full" ]]; then
  check "create group" 201 POST /api/groups '{"name":"smoke test","members":["A","B"]}'
  GID=$(python3 -c 'import json;print(json.load(open("/tmp/smoke_body"))["id"])')
  A=$(python3 -c 'import json;print(json.load(open("/tmp/smoke_body"))["members"][0]["id"])')
  B=$(python3 -c 'import json;print(json.load(open("/tmp/smoke_body"))["members"][1]["id"])')
  check "add expense" 201 POST "/api/groups/$GID/expenses" "{\"description\":\"tea\",\"amount\":\"20\",\"paid_by\":$A,\"split_between\":[$A,$B]}"
  OWED=$(python3 -c 'import json;print(json.load(open("/tmp/smoke_body"))["settle_up"][0]["amount_paise"])')
  if [[ "$OWED" == "1000" ]]; then echo "PASS  settle-up math (B owes A Rs 10)"; else echo "FAIL  settle-up math: got $OWED paise"; FAILS=$((FAILS + 1)); fi
fi

if [[ $FAILS -gt 0 ]]; then echo "SMOKE TEST FAILED ($FAILS)"; exit 1; fi
echo "SMOKE TEST PASSED"
