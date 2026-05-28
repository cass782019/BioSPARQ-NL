#!/usr/bin/env bash
# load_inferred_to_fuseki.sh -- carrega data/inferred.nt no Fuseki como urn:inferred (T2 F006).
#
# Uso:
#   bash scripts/load_inferred_to_fuseki.sh
#
# Override via env vars:
#   FUSEKI_URL    (default: http://localhost:3030/biomedical)
#   INFERRED_PATH (default: data/inferred.nt)
#   GRAPH_IRI     (default: urn:inferred)
#
# Pre-req: T008 (bash scripts/materialize_elk.sh) deve ter rodado primeiro.
# Fuseki rodando.
# Encoding ASCII puro (R-ENC-1).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FUSEKI_URL="${FUSEKI_URL:-http://localhost:3030/biomedical}"
INFERRED_PATH="${INFERRED_PATH:-${REPO_ROOT}/data/inferred.ttl}"
GRAPH_IRI="${GRAPH_IRI:-urn:inferred}"

if [ ! -f "${INFERRED_PATH}" ]; then
    echo "[FAIL] Inferred file not found: ${INFERRED_PATH}" >&2
    echo "       Run first: bash scripts/materialize_elk.sh" >&2
    exit 1
fi

echo "[+] Loading ${INFERRED_PATH} as <${GRAPH_IRI}> in ${FUSEKI_URL}..."

HTTP_CODE=$(curl -s -o /tmp/fuseki_load_response.txt -w "%{http_code}" \
    -X POST \
    -H "Content-Type: text/turtle" \
    --data-binary "@${INFERRED_PATH}" \
    "${FUSEKI_URL}/data?graph=${GRAPH_IRI}")

if [ "${HTTP_CODE}" = "200" ] || [ "${HTTP_CODE}" = "201" ] || [ "${HTTP_CODE}" = "204" ]; then
    echo "[OK] HTTP ${HTTP_CODE} - inferred loaded as <${GRAPH_IRI}>"
    exit 0
else
    echo "[FAIL] HTTP ${HTTP_CODE}" >&2
    cat /tmp/fuseki_load_response.txt >&2
    echo "" >&2
    echo "       Plano B (R-PLAN-05): se HTTP 413 (Payload Too Large)," >&2
    echo "       parar Fuseki e usar tdb2.tdbloader CLI direto" >&2
    exit 1
fi
