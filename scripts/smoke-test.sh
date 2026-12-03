#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://localhost:8080}"
BASE_URL="${BASE_URL%/}"

TMP_BODY="$(mktemp)"
trap 'rm -f "${TMP_BODY}"' EXIT

request() {
    local method="$1"
    local path="$2"
    local data="${3:-}"
    local url="${BASE_URL}${path}"

    if [ -n "${data}" ]; then
        curl -sS -o "${TMP_BODY}" -w "%{http_code}" \
            -X "${method}" \
            -H "Content-Type: application/json" \
            -d "${data}" \
            "${url}"
    else
        curl -sS -o "${TMP_BODY}" -w "%{http_code}" \
            -X "${method}" \
            "${url}"
    fi
}

assert_status() {
    local step="$1"
    local expected="$2"
    local actual="$3"

    if [ "${actual}" != "${expected}" ]; then
        echo "[FAIL] ${step}: esperado HTTP ${expected}, recebido HTTP ${actual}" >&2
        echo "Resposta: $(cat "${TMP_BODY}")" >&2
        exit 1
    fi
    echo "[OK]   ${step} (HTTP ${actual})"
}

echo "Executando smoke test em ${BASE_URL}..."

# a) GET /health -> 200 (com retentativas breves para propagação de NodePort/proxy)
STATUS="000"
for _ in $(seq 1 15); do
    if STATUS="$(request "GET" "/health" 2>/dev/null)" && [ "${STATUS}" = "200" ]; then
        break
    fi
    sleep 2
done
assert_status "GET /health" "200" "${STATUS}"

# b) GET /api/pokemon/charizard -> 200 (name == "charizard")
STATUS="$(request "GET" "/api/pokemon/charizard")"
assert_status "GET /api/pokemon/charizard" "200" "${STATUS}"
python3 - "${TMP_BODY}" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    data = json.load(fh)
assert data.get("name") == "charizard", f"Esperado name=='charizard', recebido: {data}"
PY

# c) GET /api/types/fire -> 200
STATUS="$(request "GET" "/api/types/fire")"
assert_status "GET /api/types/fire" "200" "${STATUS}"

# d) POST /api/teams -> 201 (capturando id)
STATUS="$(request "POST" "/api/teams" '{"name":"Smoke Test Team"}')"
assert_status "POST /api/teams" "201" "${STATUS}"
TEAM_ID="$(python3 - "${TMP_BODY}" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    data = json.load(fh)
team_id = data.get("id")
assert isinstance(team_id, int) and team_id > 0, f"ID de equipe inválido: {data}"
print(team_id)
PY
)"
echo "       Equipe criada com id=${TEAM_ID}"

# e) POST /api/teams/${TEAM_ID}/pokemon com charizard e 25 -> 201; repetição -> 409
STATUS="$(request "POST" "/api/teams/${TEAM_ID}/pokemon" '{"pokemon":"charizard"}')"
assert_status "POST /api/teams/${TEAM_ID}/pokemon (charizard)" "201" "${STATUS}"

STATUS="$(request "POST" "/api/teams/${TEAM_ID}/pokemon" '{"pokemon":25}')"
assert_status "POST /api/teams/${TEAM_ID}/pokemon (25)" "201" "${STATUS}"

STATUS="$(request "POST" "/api/teams/${TEAM_ID}/pokemon" '{"pokemon":"charizard"}')"
assert_status "POST /api/teams/${TEAM_ID}/pokemon (duplicado)" "409" "${STATUS}"

# f) GET /api/teams/${TEAM_ID}/analysis -> 200 (members_count == 2 e stat_averages.hp > 0)
STATUS="$(request "GET" "/api/teams/${TEAM_ID}/analysis")"
assert_status "GET /api/teams/${TEAM_ID}/analysis" "200" "${STATUS}"
python3 - "${TMP_BODY}" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    data = json.load(fh)
assert data.get("members_count") == 2, f"Esperado members_count==2, recebido: {data}"
hp = data.get("stat_averages", {}).get("hp", 0)
assert isinstance(hp, (int, float)) and hp > 0, f"Esperado stat_averages.hp > 0, recebido: {data}"
PY

# g) DELETE /api/teams/${TEAM_ID} -> 204 e GET /api/teams/${TEAM_ID} -> 404
STATUS="$(request "DELETE" "/api/teams/${TEAM_ID}")"
assert_status "DELETE /api/teams/${TEAM_ID}" "204" "${STATUS}"

STATUS="$(request "GET" "/api/teams/${TEAM_ID}")"
assert_status "GET /api/teams/${TEAM_ID} (após exclusão)" "404" "${STATUS}"

echo "Smoke test concluído com sucesso!"
