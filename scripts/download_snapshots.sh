#!/usr/bin/env bash
# download_snapshots.sh -- baixa snapshots DOID + HPO para T2 (Feature 005)
#
# Uso:
#   bash scripts/download_snapshots.sh
#
# Override URLs via env vars (R-PLAN-01 do roadmap F005):
#   DOID_URL=https://... HPO_URL=https://... bash scripts/download_snapshots.sh
#
# Saidas:
#   data/doid.owl   (~100MB, gitignored)
#   data/hp.owl     (~150MB, gitignored)
#   data/CHECKSUMS.t2 (versionado): <sha256> <url> <ISO date> por linha
#
# Pre-req: curl, sha256sum, data/ writable.
#
# Encoding ASCII puro (R-ENC-1).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA_DIR="${REPO_ROOT}/data"
CHECKSUMS_FILE="${DATA_DIR}/CHECKSUMS.t2"

DOID_URL="${DOID_URL:-http://purl.obolibrary.org/obo/doid.owl}"
HPO_URL="${HPO_URL:-http://purl.obolibrary.org/obo/hp.owl}"

DOID_OUT="${DATA_DIR}/doid.owl"
HPO_OUT="${DATA_DIR}/hp.owl"

DATE_ISO="$(date -u +%Y-%m-%d)"

mkdir -p "${DATA_DIR}"

download_one() {
    local url="$1"
    local out="$2"
    local label="$3"
    echo "[+] Downloading ${label} from ${url}..."
    if [ -f "${out}" ]; then
        echo "    (already exists at ${out}; SKIP - delete file to force re-download)"
        return 0
    fi
    curl -sL --fail -o "${out}" "${url}"
    local size_bytes
    size_bytes=$(stat -c '%s' "${out}" 2>/dev/null || stat -f '%z' "${out}")
    echo "    Downloaded ${size_bytes} bytes."
}

compute_sha() {
    local file="$1"
    sha256sum "${file}" | awk '{print $1}'
}

# Download
download_one "${DOID_URL}" "${DOID_OUT}" "DOID"
download_one "${HPO_URL}"  "${HPO_OUT}"  "HPO"

# Checksums
echo "[+] Computing SHA256..."
DOID_SHA=$(compute_sha "${DOID_OUT}")
HPO_SHA=$(compute_sha "${HPO_OUT}")

# Persist
{
    echo "${DOID_SHA} ${DOID_URL} ${DATE_ISO}"
    echo "${HPO_SHA}  ${HPO_URL}  ${DATE_ISO}"
} > "${CHECKSUMS_FILE}"

echo "[+] CHECKSUMS written to ${CHECKSUMS_FILE}:"
cat "${CHECKSUMS_FILE}"

echo "[OK] Snapshots ready."
