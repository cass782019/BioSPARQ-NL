#!/usr/bin/env bash
# load_inferred_to_fuseki.sh -- carrega data/inferred.ttl no Fuseki como urn:inferred (T2 F006).
#
# Uso:
#   bash scripts/load_inferred_to_fuseki.sh
#
# Override via env vars:
#   FUSEKI_URL    (default: http://localhost:3030/biomedical)
#   INFERRED_PATH (default: data/inferred.ttl)
#   GRAPH_IRI     (default: urn:inferred)
#
# Pre-req: bash scripts/materialize_elk.sh deve ter rodado primeiro. Fuseki rodando
# com --update e na MESMA maquina (LOAD le o arquivo pelo filesystem do servidor).
# Encoding ASCII puro (R-ENC-1).
#
# Por que SPARQL UPDATE LOAD em vez de Graph Store POST:
#   O POST de Turtle em ?graph=urn:inferred faz o Jena usar o IRI do grafo como base
#   para resolver IRIs relativos; um grafo urn: (sem parte hierarquica) e rejeitado
#   como "Bad URI" (HTTP 400). O LOAD resolve a base pelo ARQUIVO (file://), trata
#   <urn:inferred> como IRI opaco, e ainda evita upload do payload (sem risco de 413).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FUSEKI_URL="${FUSEKI_URL:-http://localhost:3030/biomedical}"
INFERRED_PATH="${INFERRED_PATH:-${REPO_ROOT}/data/inferred.ttl}"
GRAPH_IRI="${GRAPH_IRI:-urn:inferred}"

# Guarda: GRAPH_IRI entra cru na UPDATE como <...>. Whitelist de chars seguros de IRI
# (rejeita '<', '>', espaco, newline, aspas, ';' etc.) -> evita injecao via override.
case "${GRAPH_IRI}" in
    *[!A-Za-z0-9:._#/~-]*)
        echo "[FAIL] GRAPH_IRI contem caractere nao permitido: ${GRAPH_IRI}" >&2
        echo "       Permitidos: letras, digitos e : . _ # / ~ -" >&2
        exit 1 ;;
esac

if [ ! -f "${INFERRED_PATH}" ]; then
    echo "[FAIL] Inferred file not found: ${INFERRED_PATH}" >&2
    echo "       Run first: bash scripts/materialize_elk.sh" >&2
    exit 1
fi

# Absolutiza: file:// exige caminho absoluto, e o LOAD e resolvido pelo FS do servidor
# (nao pela CWD do script). Um override relativo geraria um file:// malformado.
INFERRED_PATH="$(cd "$(dirname "${INFERRED_PATH}")" && pwd)/$(basename "${INFERRED_PATH}")"

# Percent-encode para um file:// URI valido: preserva '/' e ':' (drive do Windows) e
# codifica o resto (espaco -> %20, '#', '%', etc.). Sem isso, caminhos como
# 'C:/Program Files/...' ou '/home/meu nome/...' quebram o LOAD.
_pct_encode_path() {
    local s="$1" out="" i c
    for (( i=0; i<${#s}; i++ )); do
        c="${s:i:1}"
        case "$c" in
            [a-zA-Z0-9/:._~-]) out+="$c" ;;
            *) printf -v c '%%%02X' "'${c}"; out+="$c" ;;
        esac
    done
    printf '%s' "$out"
}

# file:// URI cross-plataforma: no Windows (git-bash) cygpath converte /c/... -> C:/...
if command -v cygpath >/dev/null 2>&1; then
    FILE_URI="file:///$(_pct_encode_path "$(cygpath -m "${INFERRED_PATH}")")"
else
    FILE_URI="file://$(_pct_encode_path "${INFERRED_PATH}")"
fi

echo "[+] Loading ${INFERRED_PATH} as <${GRAPH_IRI}> in ${FUSEKI_URL} (SPARQL UPDATE LOAD)..."

# DROP SILENT + LOAD num UNICO request -> recarga idempotente (substitui, nao acumula).
# Atomico no TDB2 (backend deste projeto, --tdb2): se o LOAD falhar (arquivo ausente,
# parse, timeout), a transacao inteira faz rollback e o grafo anterior e PRESERVADO.
# (Em backend in-memory/SDB essa garantia nao se aplica.) O inferred.ttl e, de todo
# modo, artefato derivado (regeneravel por materialize_elk.sh).
# MSYS_NO_PATHCONV=1: impede o Git Bash de reescrever o file:// dentro do argumento.
HTTP_CODE=$(MSYS_NO_PATHCONV=1 curl -s -o /tmp/fuseki_load_response.txt -w "%{http_code}" \
    -X POST \
    --data-urlencode "update=DROP SILENT GRAPH <${GRAPH_IRI}>; LOAD <${FILE_URI}> INTO GRAPH <${GRAPH_IRI}>" \
    "${FUSEKI_URL}/update")

if [ "${HTTP_CODE}" = "200" ] || [ "${HTTP_CODE}" = "201" ] || [ "${HTTP_CODE}" = "204" ]; then
    echo "[OK] HTTP ${HTTP_CODE} - inferred loaded as <${GRAPH_IRI}>"
    exit 0
else
    echo "[FAIL] HTTP ${HTTP_CODE}" >&2
    cat /tmp/fuseki_load_response.txt >&2
    echo "" >&2
    echo "       Verifique: Fuseki iniciado com --update; o arquivo ${INFERRED_PATH}" >&2
    echo "       e acessivel ao servidor (mesma maquina) e LOAD de file:// habilitado." >&2
    echo "       Recuperacao (R-PLAN-05): parar o Fuseki e carregar via CLI" >&2
    echo "       'tdb2.tdbloader --loc=fuseki-db --graph=${GRAPH_IRI} ${INFERRED_PATH}'." >&2
    exit 1
fi
