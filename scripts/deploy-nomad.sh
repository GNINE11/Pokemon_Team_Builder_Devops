#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
NOMAD_DIR="${REPO_ROOT}/infrastructure/nomad"

if ! command -v nomad >/dev/null 2>&1; then
    echo "[ERRO] Binário 'nomad' não encontrado no PATH." >&2
    exit 1
fi

# Carrega variáveis de .env se existir (sem sobrescrever variáveis já exportadas no ambiente)
if [ -f "${REPO_ROOT}/.env" ]; then
    while IFS='=' read -r key value; do
        [[ -z "${key}" || "${key}" =~ ^[[:space:]]*# ]] && continue
        key="$(echo "${key}" | xargs)"
        if [ -z "${!key:-}" ]; then
            export "${key}=${value}"
        fi
    done < "${REPO_ROOT}/.env"
fi

if [ -z "${POSTGRES_PASSWORD:-}" ]; then
    echo "[ERRO] Variável POSTGRES_PASSWORD não definida. Exporte POSTGRES_PASSWORD ou configure em .env." >&2
    exit 1
fi

IMAGE_PREFIX="${IMAGE_PREFIX:-pokemon-team-builder}"
IMAGE_TAG="${IMAGE_TAG:-local-$(git -C "${REPO_ROOT}" rev-parse --short HEAD)}"
DATABASE_PORT="${DATABASE_PORT:-5432}"

if [ "${IMAGE_TAG}" = "latest" ]; then
    echo "[ERRO] A tag 'latest' não é permitida. Informe uma tag imutável em IMAGE_TAG." >&2
    exit 1
fi

export NOMAD_VAR_image_prefix="${IMAGE_PREFIX}"
export NOMAD_VAR_image_tag="${IMAGE_TAG}"
export NOMAD_VAR_postgres_password="${POSTGRES_PASSWORD}"
export NOMAD_VAR_postgres_port="${DATABASE_PORT}"

wait_for_tcp() {
    local name="$1"
    local host="$2"
    local port="$3"
    local attempts="${4:-30}"

    echo "Aguardando ${name} (${host}:${port})..."
    for _ in $(seq 1 "${attempts}"); do
        if bash -c "exec 3<>/dev/tcp/${host}/${port}" >/dev/null 2>&1; then
            echo "[OK]   ${name} aceitando conexões em ${host}:${port}"
            return 0
        fi
        sleep 2
    done

    echo "[ERRO] Timeout aguardando ${name} em ${host}:${port}" >&2
    exit 1
}

wait_for_http() {
    local name="$1"
    local url="$2"
    local attempts="${3:-30}"

    echo "Aguardando ${name} (${url})..."
    for _ in $(seq 1 "${attempts}"); do
        if curl -sf "${url}" >/dev/null 2>&1; then
            echo "[OK]   ${name} saudável em ${url}"
            return 0
        fi
        sleep 2
    done

    echo "[ERRO] Timeout aguardando ${name} em ${url}" >&2
    exit 1
}

echo "Implantando Pokémon Team Builder no Nomad..."
echo "  IMAGE_PREFIX:  ${IMAGE_PREFIX}"
echo "  IMAGE_TAG:     ${IMAGE_TAG}"
echo "  DATABASE_PORT: ${DATABASE_PORT}"

JOBS=(
    "${NOMAD_DIR}/postgres.nomad.hcl"
    "${NOMAD_DIR}/pokemon-service.nomad.hcl"
    "${NOMAD_DIR}/team-service.nomad.hcl"
    "${NOMAD_DIR}/gateway.nomad.hcl"
)

echo "Validando jobs Nomad..."
for job_file in "${JOBS[@]}"; do
    nomad job validate "${job_file}"
done

echo "Executando jobs na ordem: postgres -> pokemon-service -> team-service -> gateway..."
nomad job run "${NOMAD_DIR}/postgres.nomad.hcl"
wait_for_tcp "postgres" "127.0.0.1" "${DATABASE_PORT}" 30

nomad job run "${NOMAD_DIR}/pokemon-service.nomad.hcl"
wait_for_http "pokemon-service" "http://127.0.0.1:8001/health/ready" 30

nomad job run "${NOMAD_DIR}/team-service.nomad.hcl"
wait_for_http "team-service" "http://127.0.0.1:8002/health/ready" 30

nomad job run "${NOMAD_DIR}/gateway.nomad.hcl"
wait_for_http "gateway" "http://127.0.0.1:8080/health" 30

echo "Deploy Nomad concluído com sucesso!"
nomad job status
