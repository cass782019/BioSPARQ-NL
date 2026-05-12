"""Download ontologias e anotacoes para o projeto BioSPARQL-NL.

Le data/MANIFEST.json para descobrir URL, destino, SHA-256 e snapshot_date
de cada download. Valida SHA-256 apos download. Re-baixa se ausente OU
SHA-256 divergir. Falha de checksum apos re-download e' erro fatal.

Refatorado em 2026-05-12 (Feature 002: data layer fase 2). Substitui
DOWNLOADS hardcoded por leitura de MANIFEST.json (AD-05); valida SHA-256
(AD-06); usa prints ASCII (R-ENC-1, ADR-0013).
"""
import hashlib
import json
import logging
import socket
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MANIFEST_PATH = PROJECT_ROOT / "data" / "MANIFEST.json"
DOWNLOAD_TIMEOUT_SECONDS = 60


class ChecksumError(RuntimeError):
    pass


def _file_sha256(path: str | Path, chunk_size: int = 65536) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _read_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"MANIFEST.json nao encontrado em {MANIFEST_PATH}. "
            "Rode src.utils.manifest_builder primeiro para gera-lo."
        )
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _download_one(url: str, dest: str) -> None:
    dest_path = Path(dest)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    socket.setdefaulttimeout(DOWNLOAD_TIMEOUT_SECONDS)
    urllib.request.urlretrieve(url, dest)


def download_all() -> None:
    """Le MANIFEST.json e baixa cada entrada, validando SHA-256."""
    manifest = _read_manifest()
    downloads = manifest.get("downloads", {})
    if not downloads:
        print("[WARN] MANIFEST.downloads esta vazio. Nada a fazer.")
        return

    for key, entry in downloads.items():
        url = entry["url"]
        dest = entry["dest"]
        expected_sha = entry["sha256"]

        dest_path = Path(dest)
        need_download = True
        if dest_path.exists():
            actual_sha = _file_sha256(dest_path)
            if actual_sha == expected_sha:
                size_mb = dest_path.stat().st_size / 1024 / 1024
                print(f"[SKIP] {dest} (existe, sha-match, {size_mb:.1f} MB, sha={actual_sha[:8]})")
                need_download = False
            else:
                print(
                    f"[RE-DOWNLOAD sha-mismatch] {dest} "
                    f"(esperado={expected_sha[:8]}, atual={actual_sha[:8]})"
                )

        if need_download:
            print(f"[GET] {url}")
            print(f"        -> {dest}")
            try:
                _download_one(url, dest)
                size_mb = Path(dest).stat().st_size / 1024 / 1024
                actual_sha = _file_sha256(dest)
                if actual_sha != expected_sha:
                    raise ChecksumError(
                        f"SHA-256 nao confere para {dest} apos download. "
                        f"Esperado={expected_sha}, obtido={actual_sha}. "
                        f"URL pode ter mudado ou MANIFEST esta desatualizado."
                    )
                print(f"[OK] {dest} ({size_mb:.1f} MB, sha={actual_sha[:8]})")
            except ChecksumError:
                raise
            except Exception as e:
                logger.error("Falha ao baixar %s: %s", url, e)
                print(f"[FAIL] {dest}: {e}")
                raise


if __name__ == "__main__":
    download_all()
