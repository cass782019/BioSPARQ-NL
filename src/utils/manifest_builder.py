"""Gera data/MANIFEST.json a partir dos arquivos atuais em data/.

Feature 002 (Q-MASTER-07, AD-06): cada download e' identificado por URL
PURL OBO (versionada por data para DOID/HPO; latest para HPOA conforme
ADR-0017) + SHA-256 calculado do arquivo local + snapshot_date derivado
do mtime do filesystem (Q-DOUBT-01 estrategia b).

Uso: python -m src.utils.manifest_builder
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MANIFEST_PATH = PROJECT_ROOT / "data" / "MANIFEST.json"


def file_sha256(path: Path, chunk_size: int = 65536) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def file_entry(rel_path: str, url_template: str | None) -> dict:
    p = PROJECT_ROOT / rel_path
    if not p.exists():
        raise FileNotFoundError(f"Arquivo esperado nao encontrado: {p}")
    stat = p.stat()
    snapshot_date = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).date().isoformat()
    entry = {
        "url": url_template.format(date=snapshot_date) if url_template else "",
        "dest": rel_path.replace("\\", "/"),
        "sha256": file_sha256(p),
        "snapshot_date": snapshot_date,
        "size_bytes": stat.st_size,
    }
    return entry


def build_manifest() -> dict:
    # ADR-0017 (estendida): URLs OBO Foundry "latest" para os 3 downloads.
    # Originalmente Q-MASTER-07 pediu URLs versionadas por data
    # (http://purl.obolibrary.org/obo/<onto>/releases/<YYYY-MM-DD>/<file>),
    # mas a pratica revelou que so' datas de release oficial sao validas
    # (URLs com data arbitraria retornam 404 do upstream). snapshot_date
    # continua sendo derivado do mtime do filesystem (Q-DOUBT-01); URL e' "latest";
    # SHA-256 e' a unica prova de versao para os 3.
    doid = file_entry(
        "data/ontologies/doid.owl",
        "https://raw.githubusercontent.com/DiseaseOntology/HumanDiseaseOntology/main/src/ontology/doid.owl",
    )
    hp = file_entry(
        "data/ontologies/hp.owl",
        "http://purl.obolibrary.org/obo/hp.owl",
    )
    hpoa = file_entry(
        "data/annotations/phenotype.hpoa",
        "http://purl.obolibrary.org/obo/hp/hpoa/phenotype.hpoa",
    )

    manifest = {
        "version": "1.0.0",
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "downloads": {
            "doid": doid,
            "hp": hp,
            "hpoa": hpoa,
        },
    }

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")

    return manifest


if __name__ == "__main__":
    m = build_manifest()
    print(f"[OK] MANIFEST.json criado em {MANIFEST_PATH}")
    for key, entry in m["downloads"].items():
        size_mb = entry["size_bytes"] / 1024 / 1024
        print(f"  {key}: sha={entry['sha256'][:16]}  date={entry['snapshot_date']}  {size_mb:.1f}MB")
