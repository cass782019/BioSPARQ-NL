#!/usr/bin/env bash
# robot.sh -- wrapper Bash para lib/robot.jar
# Uso: bash scripts/robot.sh <subcommand> [args...]
# Ex.:  bash scripts/robot.sh --version
#       bash scripts/robot.sh reason --reasoner ELK --input data/doid.owl ...

set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ROBOT_JAR="${REPO_ROOT}/lib/robot.jar"

if [ ! -f "${ROBOT_JAR}" ]; then
    echo "[FAIL] ${ROBOT_JAR} not found. Run: bash scripts/setup_robot.sh" >&2
    exit 1
fi

# -Xmx4G ajuda em merges DOID+HPO+bridge grandes (R-PLAN-04 do roadmap F005).
exec java -Xmx4G -jar "${ROBOT_JAR}" "$@"
