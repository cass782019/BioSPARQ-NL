#!/usr/bin/env bash
# materialize_elk.sh -- materializa closure ELK para T2 F006.
#
# Pipeline ROBOT: merge -> reason (ELK) -> reduce -> convert (N-Triples)
#
# Uso:
#   bash scripts/materialize_elk.sh
#
# Override via env vars:
#   DOID_PATH    (default: data/doid.owl)
#   HPO_PATH     (default: data/hp.owl)
#   BRIDGE_PATH  (default: data/bridge.ttl)
#   OUTPUT_PATH  (default: data/inferred.nt)
#
# Pre-req: F005 fechada (snapshots + bridge.ttl + ROBOT 1.9.10 em lib/robot.jar).
# Encoding ASCII puro (R-ENC-1).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DOID_PATH="${DOID_PATH:-${REPO_ROOT}/data/doid.owl}"
HPO_PATH="${HPO_PATH:-${REPO_ROOT}/data/hp.owl}"
BRIDGE_PATH="${BRIDGE_PATH:-${REPO_ROOT}/data/bridge.ttl}"
OUTPUT_PATH="${OUTPUT_PATH:-${REPO_ROOT}/data/inferred.ttl}"

# Validar inputs
for f in "${DOID_PATH}" "${HPO_PATH}" "${BRIDGE_PATH}"; do
    if [ ! -f "${f}" ]; then
        echo "[FAIL] Input not found: ${f}" >&2
        echo "       Pre-req: F005 deve estar fechada (bash scripts/download_snapshots.sh + python scripts/generate_bridge.py)" >&2
        exit 1
    fi
done

mkdir -p "$(dirname "${OUTPUT_PATH}")"

echo "[+] Pipeline ROBOT: merge -> reason ELK -> reduce -> convert"
echo "    DOID:   ${DOID_PATH}"
echo "    HPO:    ${HPO_PATH}"
echo "    Bridge: ${BRIDGE_PATH}"
echo "    Output: ${OUTPUT_PATH}"

START_TOTAL=$(date +%s)

# ROBOT aceita comandos encadeados numa unica invocacao
# (merge | reason | reduce | convert) - cada um passa OWL para o proximo
bash "${REPO_ROOT}/scripts/robot.sh" \
    merge \
        --input "${DOID_PATH}" \
        --input "${HPO_PATH}" \
        --input "${BRIDGE_PATH}" \
    reason \
        --reasoner ELK \
        --include-indirect true \
    reduce \
        --reasoner ELK \
    convert \
        --format ttl \
        --output "${OUTPUT_PATH}"

ROBOT_EXIT=$?
END_TOTAL=$(date +%s)
ELAPSED=$((END_TOTAL - START_TOTAL))

if [ ${ROBOT_EXIT} -ne 0 ]; then
    echo "[FAIL] ROBOT pipeline failed (exit ${ROBOT_EXIT})" >&2
    exit ${ROBOT_EXIT}
fi

if [ ! -f "${OUTPUT_PATH}" ]; then
    echo "[FAIL] Output not produced: ${OUTPUT_PATH}" >&2
    exit 1
fi

SIZE_BYTES=$(stat -c '%s' "${OUTPUT_PATH}" 2>/dev/null || stat -f '%z' "${OUTPUT_PATH}")
echo ""
echo "[+] elapsed: ${ELAPSED}s"
echo "[+] output: ${OUTPUT_PATH}"
echo "[+] size: ${SIZE_BYTES} bytes"
echo "[OK] Materialization complete."
