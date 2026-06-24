"""Testes do loop neurosimbolico vivo (T2 F007+F008) no pipeline.

Verifica: instanciacao guardada do Componente C (checker), feedback condicional no
retry de 0-resultados (inconsistente -> D.verbalize; consistente/erro -> semantic_hint),
fallback honesto quando o checker levanta, e cache por hash da query.

Os 5 testes de test_t2_pipeline.py permanecem inalterados: com enable_semantic_check
default False, self.checker fica None e o retry continua usando semantic_hint.
ASCII puro (R-ENC-1).
"""
from __future__ import annotations

from src.pipeline.nl_to_sparql import BioSPARQLPipeline

_QUERY = "SELECT ?s WHERE { ?s a obo:DOID_1 }"


def _stub_factory(config):
    return object()


def _make(enable_t2=True, enable_semantic_check=False, **extra):
    cfg = {
        "endpoint": "http://localhost:3030/biomedical/sparql",
        "lm_studio_url": "http://localhost:1234/v1",
        "llm_model": "stub",
        "max_retries": 2,
        "top_k_examples": 3,
        "llm_timeout": 30.0,
        "fuseki_timeout": 30,
        "disable_ner": True,
        "enable_t2": enable_t2,
        "enable_semantic_check": enable_semantic_check,
    }
    cfg.update(extra)
    return BioSPARQLPipeline(cfg, backend_factory=_stub_factory)


def _drive(pipe, semantic_return):
    """Roda pipe.run com 1a tentativa 0-resultados; captura o feedback do retry.

    Retorna (lista_de_feedback_por_build, saida_final).
    """
    seen = []

    def rec_build(question, examples, feedback=None):
        seen.append(feedback)
        return ("SYS", "USER")

    pipe.build_prompt = rec_build
    pipe.generate_sparql = lambda system, user_msg: _QUERY
    pipe.validator.validate = lambda q: {"valid": True, "errors": [], "warnings": []}
    seq = iter([
        {"success": True, "results": [], "count": 0},               # 0 resultados
        {"success": True, "results": [{"s": {"value": "x"}}], "count": 1},
    ])
    pipe.execute_sparql = lambda q: next(seq)
    pipe._semantic_explanation = lambda sparql, bindings: semantic_return
    out = pipe.run("q?")
    return seen, out


# --------------------------------------------------------------- guarda do __init__
def test_checker_none_when_semantic_check_disabled():
    pipe = _make(enable_t2=True, enable_semantic_check=False)
    assert pipe.checker is None
    assert pipe.verbalizer is not None  # hint segue disponivel


def test_checker_none_when_snapshots_absent():
    pipe = _make(enable_t2=True, enable_semantic_check=True,
                 semantic_check_tbox=["data/__nao_existe__.owl"])
    assert pipe.checker is None


def test_checker_degrades_when_tbox_partial():
    # Mesmo com doid.owl presente, hp.owl ausente -> exige TODOS -> degrada p/ hint.
    pipe = _make(enable_t2=True, enable_semantic_check=True,
                 semantic_check_tbox=["data/doid.owl", "data/__missing__.owl"])
    assert pipe.checker is None


def test_reinit_with_missing_deps_clears_checker():
    """Re-init com deps agora ausentes limpa checker/tbox (degradacao idempotente)."""
    from src.t2.checker import SemanticChecker
    pipe = _make(enable_t2=True, enable_semantic_check=True)
    pipe.checker = SemanticChecker()  # simula init anterior bem-sucedido
    pipe._semantic_tbox = ["data/doid.owl"]
    pipe.config["semantic_check_tbox"] = ["data/__missing__.owl"]
    pipe._init_semantic_checker()
    assert pipe.checker is None and pipe._semantic_tbox == []


def test_init_semantic_checker_when_deps_present(monkeypatch):
    pipe = _make(enable_t2=True, enable_semantic_check=True)
    from pathlib import Path as _P
    monkeypatch.setattr(_P, "exists", lambda self: True)
    pipe.config["semantic_check_tbox"] = ["data/doid.owl", "data/hp.owl"]
    pipe._init_semantic_checker()
    from src.t2.checker import SemanticChecker
    assert isinstance(pipe.checker, SemanticChecker)
    assert pipe._semantic_tbox == ["data/doid.owl", "data/hp.owl"]


# --------------------------------------------------------------- feedback condicional
def test_inconsistent_uses_verbalize():
    pipe = _make(enable_t2=True)
    pipe.checker = object()  # presenca basta; _semantic_explanation e stubado em _drive
    axioms = ["DOID_X SubClassOf owl:Nothing"]
    seen, _ = _drive(pipe, axioms)
    assert seen[0] is None
    assert seen[1] == pipe.verbalizer.verbalize(axioms)
    assert seen[1] != pipe.verbalizer.semantic_hint("q?", _QUERY)


def test_consistent_uses_hint():
    pipe = _make(enable_t2=True)
    pipe.checker = object()
    seen, _ = _drive(pipe, [])  # [] = consistente
    assert seen[1] == pipe.verbalizer.semantic_hint("q?", _QUERY)


def test_check_unavailable_uses_hint():
    pipe = _make(enable_t2=True)
    pipe.checker = object()
    seen, _ = _drive(pipe, None)  # None = check nao rodou / erro
    assert seen[1] == pipe.verbalizer.semantic_hint("q?", _QUERY)


# --------------------------------------------------------------- fallback + cache (real)
class _RaisingChecker:
    def check_scoped(self, *a, **k):
        raise RuntimeError("boom HermiT")


def test_fallback_on_checker_raising():
    """Checker que levanta -> _semantic_explanation retorna None, sem propagar erro."""
    pipe = _make(enable_t2=True)
    pipe.checker = _RaisingChecker()
    pipe._semantic_tbox = ["data/doid.owl"]
    out = pipe._semantic_explanation(_QUERY, [])
    assert out is None
    # Falha transitoria NAO e cacheada -> a proxima chamada re-tenta o check.
    import hashlib
    key = hashlib.sha256(_QUERY.encode("utf-8")).hexdigest()
    assert key not in pipe._semantic_cache


def test_transient_failure_retries_then_succeeds():
    """Apos uma falha (nao cacheada), uma chamada seguinte re-executa o check."""
    pipe = _make(enable_t2=True)
    pipe._semantic_tbox = ["data/doid.owl"]

    class _FlakyChecker:
        def __init__(self):
            self.n = 0

        def check_scoped(self, *a, **k):
            self.n += 1
            if self.n == 1:
                raise RuntimeError("timeout transitorio")
            return (True, [])

    pipe.checker = _FlakyChecker()
    assert pipe._semantic_explanation(_QUERY, []) is None      # 1a: falha -> None
    assert pipe._semantic_explanation(_QUERY, []) == []        # 2a: re-tenta -> consistente
    assert pipe.checker.n == 2


def test_tbox_with_path_objects_degrades_cleanly():
    """semantic_check_tbox com pathlib.Path ausente degrada para None, sem TypeError."""
    from pathlib import Path
    pipe = _make(enable_t2=True, enable_semantic_check=True,
                 semantic_check_tbox=[Path("data/__missing__.owl")])
    assert pipe.checker is None


class _AttrErrChecker:
    def check_scoped(self, *a, **k):
        raise AttributeError("inesperada")


def test_fallback_on_unexpected_exception():
    """Excecao fora da lista antiga (ex.: AttributeError/ImportError) tambem cai p/ None.

    Garante a invariante 'o check NUNCA quebra o pipeline' (except Exception).
    """
    pipe = _make(enable_t2=True)
    pipe.checker = _AttrErrChecker()
    pipe._semantic_tbox = ["data/doid.owl"]
    assert pipe._semantic_explanation(_QUERY, []) is None


class _RecordChecker:
    def __init__(self):
        self.calls = []

    def check_scoped(self, abox, tbox, seeds, strip_imports=True):
        self.calls.append({"abox": abox, "seeds": seeds, "strip_imports": strip_imports})
        return (True, [])


def test_abox_none_with_seeds_uses_strip_imports_false():
    """Caso comum (subClassOf -> seeds, sem rdf:type -> abox None): check_scoped deve
    receber strip_imports=False para nao tentar parsear None como arquivo (TBox-only)."""
    pipe = _make(enable_t2=True)
    rec = _RecordChecker()
    pipe.checker = rec
    pipe._semantic_tbox = ["data/doid.owl"]
    q = ("PREFIX obo: <http://purl.obolibrary.org/obo/>\n"
         "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
         "SELECT ?s WHERE { ?s rdfs:subClassOf obo:DOID_1 }")
    out = pipe._semantic_explanation(q, [])
    assert out == []
    assert len(rec.calls) == 1
    assert rec.calls[0]["abox"] is None
    assert rec.calls[0]["strip_imports"] is False
    assert rec.calls[0]["seeds"]


class _CountChecker:
    def __init__(self):
        self.n = 0

    def check_scoped(self, *a, **k):
        self.n += 1
        return (True, [])


def test_semantic_cache_dedup():
    pipe = _make(enable_t2=True)
    pipe.checker = _CountChecker()
    pipe._semantic_tbox = ["data/doid.owl"]
    pipe._semantic_explanation(_QUERY, [])
    pipe._semantic_explanation(_QUERY, [])
    assert pipe.checker.n == 1  # 2a chamada veio do cache


def test_cache_skipped_with_nonempty_bindings():
    """Bindings nao-vazios -> nao usa nem grava cache (contrato no codigo)."""
    pipe = _make(enable_t2=True)
    pipe.checker = _CountChecker()
    pipe._semantic_tbox = ["data/doid.owl"]
    b = [{"s": {"value": "x"}}]
    pipe._semantic_explanation(_QUERY, b)
    pipe._semantic_explanation(_QUERY, b)
    assert pipe.checker.n == 2  # recomputou; cache nao aplicado
    import hashlib
    key = hashlib.sha256(_QUERY.encode("utf-8")).hexdigest()
    assert key not in pipe._semantic_cache


def test_custom_robot_script_bypasses_jar_gate(monkeypatch):
    """robot_script customizado dispensa lib/robot.jar no gate."""
    pipe = _make(enable_t2=True, enable_semantic_check=True)
    from pathlib import Path as _P
    monkeypatch.setattr(
        _P, "exists",
        lambda self: not str(self).replace("\\", "/").endswith("lib/robot.jar"))
    pipe.config["robot_script"] = "scripts/robot.sh"
    pipe.config["semantic_check_tbox"] = ["data/doid.owl", "data/hp.owl"]
    pipe._init_semantic_checker()
    from src.t2.checker import SemanticChecker
    assert isinstance(pipe.checker, SemanticChecker)


def test_eviction_bounds_cache_size(monkeypatch):
    """Cache nao cresce alem de _SEMANTIC_CACHE_MAX (evicção FIFO)."""
    import src.pipeline.nl_to_sparql as mod
    monkeypatch.setattr(mod, "_SEMANTIC_CACHE_MAX", 3)
    pipe = _make(enable_t2=True)
    pipe.checker = _CountChecker()  # (True, []) -> definitivo -> cacheia
    pipe._semantic_tbox = ["data/doid.owl"]
    pfx = "PREFIX obo: <http://purl.obolibrary.org/obo/>\n"
    for i in range(10):
        pipe._semantic_explanation(pfx + "SELECT ?s WHERE { ?s a obo:DOID_%d }" % i, [])
    assert len(pipe._semantic_cache) <= 3


def test_ablation_config_t2_semantic_flows_to_pipeline():
    """A config de ablacao t2_semantic liga enable_semantic_check e o pipeline a le."""
    from src.evaluation.ablation_configs import ABLATION_CONFIGS
    cfg = ABLATION_CONFIGS["t2_semantic"]
    assert cfg.get("enable_t2") is True and cfg.get("enable_semantic_check") is True
    pipe = _make(**cfg)
    assert pipe.config.get("enable_semantic_check") is True


def test_semantic_stats_counts_runs_and_inconsistencies():
    """Contadores auditaveis: ran incrementa por checagem executada; inconsistent so
    quando o checker acusa inconsistencia."""
    pipe = _make(enable_t2=True)
    pipe._semantic_tbox = ["data/doid.owl"]
    qs = ["PREFIX obo: <http://purl.obolibrary.org/obo/> SELECT ?s WHERE { ?s a obo:DOID_%d }" % i
          for i in range(3)]

    class _MixedChecker:
        def __init__(self):
            self.n = 0

        def check_scoped(self, *a, **k):
            self.n += 1
            # 1a: inconsistente com axiomas; 2a: inconsistente SEM axiomas (False, []);
            # 3a: consistente. As duas primeiras devem contar como inconsistencia.
            return {1: (False, ["X SubClassOf owl:Nothing"]),
                    2: (False, [])}.get(self.n, (True, []))

    pipe.checker = _MixedChecker()
    for q in qs:
        pipe._semantic_explanation(q, [])
    assert pipe._semantic_stats == {"ran": 3, "inconsistent": 2}


def test_short_circuit_when_no_seeds():
    """Query sem classe obo nem rdf:type -> nenhuma chamada ROBOT."""
    pipe = _make(enable_t2=True)
    pipe.checker = _CountChecker()
    pipe._semantic_tbox = ["data/doid.owl"]
    out = pipe._semantic_explanation(
        'SELECT ?l WHERE { ?d rdfs:label ?l . FILTER(CONTAINS(?l, "x")) }', [])
    assert out is None and pipe.checker.n == 0
