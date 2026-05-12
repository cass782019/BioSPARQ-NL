# ADR-0017: URLs "latest" do upstream + SHA-256 como prova de versão no MANIFEST.json

Status: accepted
Data: 2026-05-12
Substitui: nenhuma
Relaciona: ADR-0001 (Fuseki/TDB2), ADR-0004 (MIM/OMIM cross-graph)

## Contexto

A Feature 002 (refator atômico da camada de dados — Fase 2 do cutover) introduz `data/MANIFEST.json` (AD-06) para registrar URL + SHA-256 + `snapshot_date` de cada download externo: DOID (`doid.owl`), HPO (`hp.owl`) e HPOA (`phenotype.hpoa`).

Q-MASTER-07 (decisão de Cassiano endossada na revisão Reversa de 2026-05-12) escolheu "ambos — SHA-256 + PURL pin". A primeira tentativa usou URLs PURL OBO versionadas por data (`http://purl.obolibrary.org/obo/<onto>/releases/<YYYY-MM-DD>/<file>`).

**A prática revelou** que essas URLs versionadas **só funcionam para datas de release oficial** do OBO Foundry — datas arbitrárias derivadas do `mtime` do filesystem retornam HTTP 404. Especificamente:

- **DOID** publica releases via GitHub (`raw.githubusercontent.com/DiseaseOntology/HumanDiseaseOntology/main/src/ontology/doid.owl`), não via PURL OBO versionada por data.
- **HPO** publica `http://purl.obolibrary.org/obo/hp.owl` como "latest"; URLs versionadas existem mas exigem data exata de release.
- **HPOA** publica `http://purl.obolibrary.org/obo/hp/hpoa/phenotype.hpoa` como "latest"; **não publica releases versionadas por data**.

Forçar URLs versionadas por data exigiria pesquisar OBO Foundry para descobrir a release oficial mais recente — fricção operacional incompatível com a prática do projeto.

## Decisão

`MANIFEST.json` registra para os 3 downloads:

- **`url`**: URL "latest" do upstream — fonte autoritativa do arquivo. Não inclui data.
  - DOID: `https://raw.githubusercontent.com/DiseaseOntology/HumanDiseaseOntology/main/src/ontology/doid.owl`
  - HPO: `http://purl.obolibrary.org/obo/hp.owl`
  - HPOA: `http://purl.obolibrary.org/obo/hp/hpoa/phenotype.hpoa`
- **`sha256`**: hex de 64 caracteres — **única prova autoritativa de versão**. Se o upstream alterar o arquivo, o SHA-256 vai divergir e `download_all()` re-baixa automaticamente.
- **`snapshot_date`**: ISO 8601 (date) derivado do `os.path.getmtime` do arquivo local quando o MANIFEST foi gerado (Q-DOUBT-01 estratégia b). Documenta **quando** o snapshot foi capturado nesta instância, não quando a release foi publicada upstream.

## Consequências

- **Reprodutibilidade absoluta** para qualquer release exige preservar o arquivo baixado localmente (em backup, git LFS, ou repositório de dados próprio). Sem o arquivo local, é impossível recuperar exatamente a mesma versão se o upstream for atualizado.
- **Citação no paper** deve referenciar **SHA-256** do snapshot ("DOID `sha256:d23d1a034075abd3...`, baixado em 2026-05-12"), não apenas URL.
- **Re-execução de `download_data.download_all()`** em outra máquina com mesmo `MANIFEST.json` **pode falhar** se o upstream tiver atualizado o arquivo desde a captura: re-download retorna nova versão; SHA-256 não confere; `ChecksumError` é levantada. Isso é o comportamento esperado — sinal de que a versão upstream mudou.
- **Inconsistência aceita com Q-MASTER-07** (que pediu "PURL pin"): substituímos pin por data por pin por hash. O hash é mais forte como prova de integridade; menos legível como referência de release.
- **Em features futuras**, se OBO Foundry padronizar URLs versionadas funcionais para os 3 downloads, reavaliar e migrar gradualmente.

## Notas

- Inicialmente a F002 considerou URLs como `http://purl.obolibrary.org/obo/doid/releases/<DATE>/doid.owl`, mas o smoke test (T018) revelou 404 para datas não-oficiais. Esta ADR consolida o aprendizado.
- Esta decisão **não viola** o princípio de reprodutibilidade do paper — apenas muda o **mecanismo** de prova (hash em vez de URL versionada).
