"""GATE 7 - Integracao backend_factory src->src2 via BioSPARQLPipeline.

Gerado por Reversa Feature 003 (RF-14). Valida o contrato D-05 do roadmap:
(a) BioSPARQLPipeline(config, backend_factory=mock) e instanciavel;
(b) o mock recebe (config) como argumento posicional;
(c) pipeline.run(...) devolve dict com chaves XAI esperadas.

Usa unittest.mock.MagicMock (stdlib) para isolar EntityLinker, FAISS,
SchemaValidator e o proprio backend - nao invoca CLI real, nao depende
de Fuseki nem de LM Studio.

Encoding ASCII (R-ENC-1, ADR-0013).
"""
import sys
from unittest.mock import MagicMock, patch


CHECKS = []


def _record(name, ok, detail):
    CHECKS.append((name, ok, detail))


def main():
    config = {
        "endpoint": "http://localhost:3030/biomedical/sparql",
        "lm_studio_url": "http://localhost:1234/v1",
        "llm_model": "auto",
        "max_retries": 2,
        "top_k_examples": 3,
        "llm_timeout": 300,
        "fuseki_timeout": 30,
        "backend": "claude_cli",
    }

    mocked_backend = MagicMock(name="ClaudeCLIBackendMock")
    mocked_backend.generate.return_value = (
        "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
        "SELECT ?s WHERE { GRAPH <urn:doid> { ?s rdfs:label ?l } } LIMIT 1"
    )

    mock_factory = MagicMock(name="src2_create_backend")
    mock_factory.return_value = mocked_backend
    mock_factory.__module__ = "src2.pipeline.llm_backends"
    mock_factory.__name__ = "create_backend"

    isolated_entity_linker = MagicMock()
    isolated_entity_linker.extract.return_value = []

    fake_sparql_result = {
        "success": True,
        "results": [{"s": {"value": "http://purl.obolibrary.org/obo/DOID_0001"}}],
        "count": 1,
    }

    try:
        with patch("src.pipeline.nl_to_sparql.EntityLinker", return_value=isolated_entity_linker), \
             patch("src.pipeline.nl_to_sparql.faiss.read_index", side_effect=Exception("isolated")), \
             patch(
                 "src.pipeline.nl_to_sparql.SchemaValidator",
                 return_value=MagicMock(
                     validate=MagicMock(return_value={"valid": True, "errors": [], "warnings": []}),
                     format_feedback=MagicMock(return_value=""),
                 ),
             ):
            from src.pipeline.nl_to_sparql import BioSPARQLPipeline
            pipeline = BioSPARQLPipeline(config=config, backend_factory=mock_factory)
            _record(
                "(a) BioSPARQLPipeline instanciavel com backend_factory injetado",
                pipeline is not None and pipeline.backend is mocked_backend,
                f"backend={type(pipeline.backend).__name__}",
            )
            mock_factory.assert_called_once_with(config)
            _record(
                "(b) factory recebeu (config) como unico argumento posicional",
                mock_factory.call_args == ((config,), {}),
                str(mock_factory.call_args),
            )

            with patch.object(pipeline, "execute_sparql", return_value=fake_sparql_result):
                result = pipeline.run("Quais sao as doencas relacionadas a Marfan?")

            expected_keys = {"question", "sparql", "validation", "execution", "attempts", "success"}
            actual_keys = set(result.keys())
            _record(
                "(c) pipeline.run(...) retorna dict com chaves XAI esperadas",
                expected_keys.issubset(actual_keys),
                f"chaves: {sorted(actual_keys)}",
            )
    except Exception as e:
        _record("integracao backend_factory", False, f"excecao: {type(e).__name__}: {e}")

    print("=" * 60)
    print("[gate7] backend_factory src->src2 integration")
    print("=" * 60)
    all_ok = True
    for name, ok, detail in CHECKS:
        status = "[OK]" if ok else "[FAIL]"
        print(f"  {status} {name} | {detail}")
        if not ok:
            all_ok = False
    print("=" * 60)
    if all_ok:
        print("[OK] gate7 backend_factory integration OK")
        return 0
    print("[FAIL] gate7 backend_factory integration FAILED")
    return 1


if __name__ == "__main__":
    sys.exit(main())
