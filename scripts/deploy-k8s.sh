#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
K8S_DIR="${REPO_ROOT}/infrastructure/kubernetes"
NAMESPACE="pokemon-team-builder"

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

if [ "${IMAGE_TAG}" = "latest" ]; then
    echo "[ERRO] A tag 'latest' não é permitida. Informe uma tag imutável em IMAGE_TAG." >&2
    exit 1
fi

apply_manifest_with_image() {
    local manifest_path="$1"
    sed \
        -e "s|ghcr.io/USUARIO|${IMAGE_PREFIX}|g" \
        -e "s|:IMAGE_TAG|:${IMAGE_TAG}|g" \
        "${manifest_path}" | kubectl apply -f -
}

echo "Implantando Pokémon Team Builder no Kubernetes..."
echo "  Namespace:    ${NAMESPACE}"
echo "  IMAGE_PREFIX: ${IMAGE_PREFIX}"
echo "  IMAGE_TAG:    ${IMAGE_TAG}"

kubectl apply -f "${K8S_DIR}/namespace.yaml"
kubectl apply -f "${K8S_DIR}/configmap.yaml"

kubectl create secret generic app-secret \
    --namespace "${NAMESPACE}" \
    --from-literal="POSTGRES_PASSWORD=${POSTGRES_PASSWORD}" \
    --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -f "${K8S_DIR}/postgres.yaml"
kubectl rollout status statefulset/postgres -n "${NAMESPACE}" --timeout=180s

apply_manifest_with_image "${K8S_DIR}/pokemon-service.yaml"
apply_manifest_with_image "${K8S_DIR}/team-service.yaml"

kubectl rollout status deployment/pokemon-service -n "${NAMESPACE}" --timeout=180s
kubectl rollout status deployment/team-service -n "${NAMESPACE}" --timeout=180s

apply_manifest_with_image "${K8S_DIR}/gateway.yaml"
kubectl rollout status deployment/gateway -n "${NAMESPACE}" --timeout=180s

echo "Deploy Kubernetes concluído com sucesso!"
