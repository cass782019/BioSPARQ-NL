#!/usr/bin/env bash
# serve_and_load.sh -- sobe Fuseki in-memory (DETACHED, persiste apos o script) e
# carrega urn:doid/hpo/hpoa/inferred. NAO mata o Fuseki ao sair (para iteracao).
# Para parar depois: pkill -f fuseki-server  (ou taskkill no java do fuseki).
# Encoding ASCII puro.
set -uo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "${REPO_ROOT}"
DATA="${REPO_ROOT}/data"
HPOA_TTL="${DATA}/hpoa.ttl"
EP="http://localhost:3030/biomedical"
JAR="$(cygpath -m tools/apache-jena-fuseki-6.1.0/fuseki-server.jar)"

# ja no ar? entao so confirma
if curl -s -m 2 "http://localhost:3030/$/ping" >/dev/null 2>&1; then
    echo "[OK] Fuseki ja no ar"
else
    echo "[+] subindo Fuseki (detached)"
    MSYS_NO_PATHCONV=1 nohup java -Xmx8G -jar "${JAR}" --update --mem /biomedical \
        > /tmp/fuseki_server.log 2>&1 &
    disown
    for i in $(seq 1 60); do
        curl -s -m 2 "http://localhost:3030/$/ping" >/dev/null 2>&1 && { echo "[OK] up (${i}s)"; break; }
        sleep 1
        [ "${i}" = "60" ] && { cat /tmp/fuseki_server.log; echo "[FAIL] Fuseki"; exit 1; }
    done
fi

load_graph() {
    local file="$1" graph="$2"
    [ -f "${file}" ] || { echo "[FAIL] ausente ${file}"; exit 1; }
    local abs; abs="$(cygpath -m -a "${file}")"
    local resp code
    resp=$(MSYS_NO_PATHCONV=1 curl -s -w $'\n%{http_code}' -X POST \
        --data-urlencode "update=LOAD <file:///${abs}> INTO GRAPH <${graph}>" "${EP}/update")
    code=$(printf '%s' "${resp}" | tail -n1)
    case "${code}" in 200|201|204) echo "[OK] ${graph} (${code})";;
        *) echo "[FAIL] ${graph} ${code}: $(printf '%s' "${resp}" | sed '$d')"; exit 1;; esac
}
# so carrega se vazio (idempotente)
N=$(MSYS_NO_PATHCONV=1 curl -s "${EP}/sparql" --data-urlencode \
    "query=SELECT (COUNT(*) AS ?n) WHERE { GRAPH <urn:inferred> { ?s ?p ?o } }" \
    -H "Accept: text/csv" 2>/dev/null | tail -n1)
if [ "${N:-0}" -gt 1000000 ] 2>/dev/null; then
    echo "[OK] grafos ja carregados (urn:inferred=${N})"
else
    echo "[+] carregando 4 grafos..."
    load_graph "${DATA}/doid.owl"     "urn:doid"
    load_graph "${DATA}/hp.owl"       "urn:hpo"
    load_graph "${HPOA_TTL}"          "urn:hpoa"
    load_graph "${DATA}/inferred.ttl" "urn:inferred"
fi
echo "[OK] Fuseki pronto em ${EP} (segue rodando)"
