#!/usr/bin/env bash
# setup_robot.sh -- baixa robot.jar para T2 (Feature 005)
#
# Uso:
#   bash scripts/setup_robot.sh
#
# Override URL via env var:
#   ROBOT_URL=https://... bash scripts/setup_robot.sh
#
# Saidas:
#   lib/robot.jar  (~50MB, gitignored)
#
# Pre-req: curl, lib/ writable, Java 11+ no PATH.
#
# Encoding ASCII puro (R-ENC-1).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LIB_DIR="${REPO_ROOT}/lib"
ROBOT_JAR="${LIB_DIR}/robot.jar"

# Default: ultima release oficial. Update aqui quando uma nova release sair.
# Verificar https://github.com/ontodev/robot/releases
ROBOT_URL="${ROBOT_URL:-https://github.com/ontodev/robot/releases/latest/download/robot.jar}"

mkdir -p "${LIB_DIR}"

if [ -f "${ROBOT_JAR}" ]; then
    echo "[+] robot.jar already exists at ${ROBOT_JAR}; SKIP (delete to force re-download)."
else
    echo "[+] Downloading robot.jar from ${ROBOT_URL}..."
    curl -sL --fail -o "${ROBOT_JAR}" "${ROBOT_URL}"
    SIZE_BYTES=$(stat -c '%s' "${ROBOT_JAR}" 2>/dev/null || stat -f '%z' "${ROBOT_JAR}")
    echo "    Downloaded ${SIZE_BYTES} bytes."
fi

echo "[+] Testing robot.sh wrapper..."
if bash "${REPO_ROOT}/scripts/robot.sh" --version 2>&1 | head -3; then
    echo "[OK] ROBOT installed and runnable."
else
    echo "[FAIL] robot.sh failed; verify Java 11+ in PATH."
    exit 1
fi
