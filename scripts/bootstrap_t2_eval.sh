#!/usr/bin/env bash
# bootstrap_t2_eval.sh -- bootstrap completo + avaliacao end-to-end da camada T2.
#
# Faz TUDO do zero num checkout limpo:
#   1. baixa Apache Jena Fuseki (binario)
#   2. baixa snapshots DOID + HPO
#   3. baixa phenotype.hpoa e converte para Turtle
#   4. baixa ROBOT (reasoner ELK)
#   5. materializa a clausura ELK -> data/inferred.ttl
#   6. sobe Fuseki in-memory
#   7. carrega urn:doid, urn:hpo, urn:hpoa, urn:inferred
#   8. roda gate1 (valida grafos base)
#   9. roda scripts/run_t2_eval.py (mede recuperacao das 9 irredutiveis)
#  10. para o Fuseki
#
# Idempotente: pula downloads/artefatos que ja existem.
# Encoding ASCII puro (R-ENC-1).

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${REPO_ROOT}"

# Console Windows e cp1252; prints com emoji (ex.: hpoa_to_rdf.py) quebram sem isto.
export PYTHONIOENCODING=utf-8

PY="${REPO_ROOT}/.venv/Scripts/python.exe"
DATA="${REPO_ROOT}/data"
TOOLS="${REPO_ROOT}/tools"
FUSEKI_VER="6.1.0"
FUSEKI_DIR="${TOOLS}/apache-jena-fuseki-${FUSEKI_VER}"
FUSEKI_JAR="${FUSEKI_DIR}/fuseki-server.jar"
FUSEKI_URL="https://dlcdn.apache.org/jena/binaries/apache-jena-fuseki-${FUSEKI_VER}.tar.gz"
FUSEKI_ENDPOINT="http://localhost:3030/biomedical"
HPOA_URL="http://purl.obolibrary.org/obo/hp/hpoa/phenotype.hpoa"
HPOA_TSV="${DATA}/annotations/phenotype.hpoa"
HPOA_TTL="${DATA}/hpoa.ttl"

step() { echo ""; echo "===== STEP $* ====="; }
ok()   { echo "[OK] $*"; }
die()  { echo "[FAIL] $*" >&2; exit 1; }

# ---------------------------------------------------------------- 1. Fuseki
step "1/10 Fuseki binary (${FUSEKI_VER})"
if [ -f "${FUSEKI_JAR}" ]; then
    ok "fuseki-server.jar ja existe"
else
    mkdir -p "${TOOLS}"
    echo "[+] baixando ${FUSEKI_URL}"
    curl -sL --fail -o /tmp/fuseki.tar.gz "${FUSEKI_URL}" || die "download Fuseki"
    tar xzf /tmp/fuseki.tar.gz -C "${TOOLS}" || die "extract Fuseki"
    [ -f "${FUSEKI_JAR}" ] || die "fuseki-server.jar nao encontrado apos extract"
    ok "Fuseki instalado em ${FUSEKI_DIR}"
fi

# ---------------------------------------------------------------- 2. snapshots
step "2/10 snapshots DOID + HPO"
if [ -f "${DATA}/doid.owl" ] && [ -f "${DATA}/hp.owl" ]; then
    ok "doid.owl + hp.owl ja existem"
else
    [ -f "${DATA}/CHECKSUMS.t2" ] && cp "${DATA}/CHECKSUMS.t2" "${DATA}/CHECKSUMS.t2.pinned.bak"
    bash scripts/download_snapshots.sh || die "download_snapshots"
fi
ls -la "${DATA}/doid.owl" "${DATA}/hp.owl" | awk '{print "    "$5, $9}'

# ---------------------------------------------------------------- 3. HPOA
step "3/10 HPOA download + conversao TSV->Turtle"
if [ -f "${HPOA_TTL}" ]; then
    ok "hpoa.ttl ja existe"
else
    mkdir -p "$(dirname "${HPOA_TSV}")"
    if [ ! -f "${HPOA_TSV}" ]; then
        echo "[+] baixando ${HPOA_URL}"
        curl -sL --fail -o "${HPOA_TSV}" "${HPOA_URL}" || die "download hpoa"
    fi
    echo "[+] convertendo via src/utils/hpoa_to_rdf.py"
    # Paths relativos: Windows python.exe nao entende caminhos MSYS (/c/...);
    # o cwd ja e REPO_ROOT, entao caminhos relativos resolvem corretamente.
    PYTHONPATH=. "${PY}" -c "
from src.utils.hpoa_to_rdf import convert_hpoa_to_rdf
n = convert_hpoa_to_rdf('data/annotations/phenotype.hpoa', 'data/hpoa.ttl')
print('[+] hpoa triplas convertidas:', n)
" || die "conversao hpoa"
fi
ls -la "${HPOA_TTL}" | awk '{print "    "$5, $9}'

# ---------------------------------------------------------------- 4. ROBOT
step "4/10 ROBOT (reasoner ELK)"
if [ -f "${REPO_ROOT}/lib/robot.jar" ]; then
    ok "robot.jar ja existe"
else
    bash scripts/setup_robot.sh || die "setup_robot"
fi

# ---------------------------------------------------------------- 5. materializa
step "5/10 materializacao ELK (~5-15min)"
if [ -f "${DATA}/inferred.ttl" ]; then
    ok "inferred.ttl ja existe ($(stat -c '%s' "${DATA}/inferred.ttl" 2>/dev/null) bytes)"
else
    bash scripts/materialize_elk.sh || die "materialize_elk"
fi

# ---------------------------------------------------------------- 6. Fuseki up
step "6/10 subindo Fuseki in-memory"
# java.exe (Windows) nao entende caminho MSYS /c/...; cygpath -m da C:/... .
# MSYS_NO_PATHCONV=1 evita que /biomedical vire um caminho Windows.
FUSEKI_JAR_WIN="$(cygpath -m "${FUSEKI_JAR}")"
MSYS_NO_PATHCONV=1 java -Xmx8G -jar "${FUSEKI_JAR_WIN}" --update --mem /biomedical \
    > /tmp/fuseki_server.log 2>&1 &
FUSEKI_PID=$!
echo "[+] Fuseki PID ${FUSEKI_PID}, aguardando ping..."
trap 'echo "[+] parando Fuseki ${FUSEKI_PID}"; kill ${FUSEKI_PID} 2>/dev/null' EXIT
for i in $(seq 1 60); do
    if curl -s -m 3 "http://localhost:3030/$/ping" >/dev/null 2>&1; then
        ok "Fuseki no ar (${i}s)"; break
    fi
    sleep 1
    [ "${i}" = "60" ] && { cat /tmp/fuseki_server.log; die "Fuseki nao subiu em 60s"; }
done

# ---------------------------------------------------------------- 7. load graphs
step "7/10 carregando grafos"
# Fuseki 6.1.0 rejeita 'urn:doid' no Graph Store Protocol (validacao RFC-8141
# estrita: urn precisa de urn:<NID>:<NSS>). O parser do SPARQL UPDATE e lenientee
# aceita <urn:doid>. Usamos LOAD <file://abs> INTO GRAPH <urn:X>: aceita o urn,
# le o arquivo no servidor (sem limite de corpo HTTP) e parseia .owl e .ttl.
load_graph() {
    local file="$1" graph="$2"
    [ -f "${file}" ] || die "arquivo ausente: ${file}"
    local abs; abs="$(cygpath -m -a "${file}")"
    echo "[+] ${graph} <- ${file}"
    local resp code body
    resp=$(MSYS_NO_PATHCONV=1 curl -s -w $'\n%{http_code}' -X POST \
        --data-urlencode "update=LOAD <file:///${abs}> INTO GRAPH <${graph}>" \
        "${FUSEKI_ENDPOINT}/update")
    code=$(printf '%s' "${resp}" | tail -n1)
    body=$(printf '%s' "${resp}" | sed '$d')
    case "${code}" in
        200|201|204) ok "${graph} HTTP ${code}" ;;
        *) echo "[FAIL] ${graph} HTTP ${code}: ${body}"; die "load ${graph}" ;;
    esac
}
load_graph "${DATA}/doid.owl"     "urn:doid"
load_graph "${DATA}/hp.owl"       "urn:hpo"
load_graph "${HPOA_TTL}"          "urn:hpoa"
load_graph "${DATA}/inferred.ttl" "urn:inferred"

# ---------------------------------------------------------------- 8. gate1
step "8/10 gate1 (valida grafos base)"
PYTHONPATH=. "${PY}" gates/gate1_check.py || echo "[WARN] gate1 reportou falhas (segue mesmo assim)"

# ---------------------------------------------------------------- 9. eval T2
step "9/10 avaliacao T2 end-to-end"
PYTHONPATH=. "${PY}" scripts/run_t2_eval.py --out output/t2_recovery_report || die "run_t2_eval"

# ---------------------------------------------------------------- 10. fim
step "10/10 concluido"
ok "relatorio em output/t2_recovery_report.json / .md"
echo "[+] (Fuseki sera parado pelo trap EXIT)"
