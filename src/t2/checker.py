"""SemanticChecker -- implementacao concreta de ISemanticChecker (F007).

Verifica consistencia DL (HermiT via ROBOT) de um abox RDF + modulo tbox, e,
quando inconsistente, extrai a justificativa (axiomas) via ROBOT explain.

HONESTIDADE (contrato): um SELECT SPARQL retorna *bindings*, nao triplas -- nao
ha abox. Por isso check() opera sobre RDF concreto (caminho de arquivo ou
rdflib.Graph) ou faz checagem TBox-only (abox=None), e RECUSA abox em formato de
bindings (lista de dicts) com TypeError. Uso real (RF-13): validar a bridge +
ontologia uma vez (scripts/check_consistency.py), NAO no hot path de cada SELECT.

Spec: espec_v0.2.md secao 3.4 (Componente C).
Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

import rdflib

from src.t2.interfaces import ISemanticChecker  # noqa: F401 (documenta o contrato)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROBOT = REPO_ROOT / "scripts" / "robot.sh"

# Sinais de inconsistencia na saida do ROBOT/HermiT.
_INCONSISTENT_MARKERS = ("is inconsistent", "ontology is inconsistent", "unsatisfiable")


class SemanticChecker:
    """Implementa ISemanticChecker via ROBOT + HermiT."""

    def __init__(self, robot_script: str | None = None, reasoner: str = "HermiT",
                 timeout: int = 600) -> None:
        self.robot_script = Path(robot_script) if robot_script else DEFAULT_ROBOT
        self.reasoner = reasoner
        self.timeout = timeout

    def check(self, abox, tbox_module) -> tuple:
        """Retorna (consistent: bool, explanation: list[str]).

        abox: caminho RDF (str/Path), rdflib.Graph, ou None (TBox-only).
              Uma lista (formato de bindings de SELECT) levanta TypeError.
        tbox_module: caminho OWL (str/Path) ou lista de caminhos.
        explanation: lista de axiomas (vazia quando consistente).
        """
        inputs, tmp = self._resolve_inputs(abox, tbox_module)
        try:
            ok, raw = self._run_reason(inputs)
            if ok:
                return True, []
            # Inconsistente -> tentar justificativa
            explanation = self._explain(inputs)
            if not explanation:
                explanation = [ln.strip() for ln in raw.splitlines()
                               if any(m in ln.lower() for m in _INCONSISTENT_MARKERS)]
            return False, explanation
        finally:
            if tmp is not None:
                tmp.cleanup()

    # ---------------------------------------------------------------- internos
    def _resolve_inputs(self, abox, tbox_module):
        """Normaliza abox+tbox em lista de caminhos de input do ROBOT.

        Retorna (lista_de_paths, tmpdir_ou_None). tmpdir mantem vivo o ttl
        serializado de um rdflib.Graph ate o fim do check.
        """
        if isinstance(abox, (list, dict)):
            raise TypeError(
                "abox em formato de bindings (SELECT) nao e um abox RDF valido; "
                "passe um caminho RDF, um rdflib.Graph, ou None (TBox-only)."
            )

        inputs: list[str] = []
        tmp = None
        if abox is not None:
            if isinstance(abox, rdflib.Graph):
                tmp = tempfile.TemporaryDirectory()
                p = Path(tmp.name) / "abox.ttl"
                abox.serialize(destination=str(p), format="turtle")
                inputs.append(str(p))
            else:
                inputs.append(str(abox))

        if tbox_module is None:
            tbox_list = []
        elif isinstance(tbox_module, (list, tuple)):
            tbox_list = list(tbox_module)
        else:
            tbox_list = [tbox_module]
        inputs.extend(str(t) for t in tbox_list)

        if not inputs:
            raise ValueError("check() exige ao menos um input (abox ou tbox_module).")
        return inputs, tmp

    # ---- escala: modulo STAR + strip de imports (correcao do HermiT intratavel)
    def check_scoped(self, abox, tbox_paths, seed_terms: list[str],
                     strip_imports: bool = True) -> tuple:
        """Versao tratavel de check(): em vez de raciocinar sobre a ontologia
        inteira (HermiT explode em DOID+HP), extrai um modulo STAR de cada tbox
        semeado por seed_terms (locality-based module, pequeno) e roda HermiT
        sobre abox + modulos. Tambem remove owl:imports do abox para nao puxar
        as ontologias completas.

        seed_terms: IRIs (str) de classes/entidades de interesse (ex.: classes
        DOID referenciadas por uma consulta). Modulo vazio => HermiT trivial.
        """
        if isinstance(abox, (list, dict)):
            raise TypeError("abox de SELECT (bindings) nao e RDF; ver check().")
        # strip_imports so se aplica a um abox concreto. Com abox=None (check TBox-only
        # sobre o modulo semeado) nao ha o que stripar, e _maybe_strip_imports tentaria
        # parsear None como arquivo -> coage para False.
        if abox is None:
            strip_imports = False
        tmps: list = []
        modules: list = []
        try:
            for t in (tbox_paths or []):
                with tempfile.TemporaryDirectory() as td_extract:
                    mod = self._extract_star_module(str(t), seed_terms,
                                                    Path(td_extract) / "module.owl")
                    # copia para um tmp persistente ate o fim do reason
                    keep = tempfile.NamedTemporaryFile(suffix=".owl", delete=False)
                    keep.write(Path(mod).read_bytes())
                    keep.close()
                    modules.append(keep.name)
            abox_path = self._maybe_strip_imports(abox, tmps) if strip_imports else abox
            return self.check(abox_path, modules)
        finally:
            # Limpa o abox temporario (tmps) E os modulos STAR (modules):
            # NamedTemporaryFile(delete=False) nao se auto-remove e vazaria por chamada.
            for m in tmps + modules:
                try:
                    Path(m).unlink()
                except OSError:
                    pass

    def _extract_star_module(self, tbox_path: str, seed_terms: list[str], out: Path) -> Path:
        """robot extract --method STAR semeado por seed_terms. Modulo vazio se
        nenhum termo casar (entao HermiT roda sobre conjunto minimo)."""
        seed = Path(str(out) + ".seed.txt")
        seed.write_text("\n".join(seed_terms) + "\n", encoding="utf-8")
        args = ["extract", "--method", "STAR", "--input", tbox_path,
                "--term-file", str(seed), "--output", str(out)]
        res = self._robot(args)
        if res.returncode != 0 or not out.exists():
            raise RuntimeError(
                f"ROBOT extract STAR falhou (exit {res.returncode}):\n"
                f"{(res.stdout or '') + (res.stderr or '')}"[:800]
            )
        return out

    def _maybe_strip_imports(self, abox, tmps: list) -> str:
        """Remove owl:imports de um abox ttl/owl para nao carregar a ontologia
        inteira. Retorna caminho (possivelmente temporario)."""
        import rdflib as _rdflib
        from rdflib.namespace import OWL as _OWL
        g = _rdflib.Graph()
        if isinstance(abox, _rdflib.Graph):
            g = abox
        else:
            g.parse(str(abox), format="turtle")
        had = list(g.triples((None, _OWL.imports, None)))
        if not had:
            return str(abox) if not isinstance(abox, _rdflib.Graph) else self._serialize_tmp(g, tmps)
        for t in had:
            g.remove(t)
        return self._serialize_tmp(g, tmps)

    @staticmethod
    def _serialize_tmp(g, tmps: list) -> str:
        f = tempfile.NamedTemporaryFile(suffix=".ttl", delete=False)
        f.close()
        g.serialize(destination=f.name, format="turtle")
        tmps.append(f.name)
        return f.name

    def _robot(self, args: list[str]):
        cmd = ["bash", str(self.robot_script), *args]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)

    def _run_reason(self, inputs: list[str]) -> tuple[bool, str]:
        """Roda `robot [merge] reason --reasoner HermiT`. Retorna (consistente, saida_bruta).

        ROBOT reason aceita apenas um --input; com >1 input encadeamos merge -> reason.
        """
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "reasoned.owl"
            if len(inputs) > 1:
                args = ["merge"]
                for i in inputs:
                    args += ["--input", i]
                args += ["reason", "--reasoner", self.reasoner, "--output", str(out)]
            else:
                args = ["reason", "--reasoner", self.reasoner,
                        "--input", inputs[0], "--output", str(out)]
            res = self._robot(args)
            blob = (res.stdout or "") + "\n" + (res.stderr or "")
            if res.returncode == 0 and out.exists():
                return True, blob
            if any(m in blob.lower() for m in _INCONSISTENT_MARKERS):
                return False, blob
            # Falha que NAO e inconsistencia (jar ausente, OOM, etc.) -> erro real
            raise RuntimeError(f"ROBOT reason falhou (exit {res.returncode}):\n{blob[:800]}")

    def _explain(self, inputs: list[str]) -> list[str]:
        """Roda `robot explain -M inconsistency` e extrai axiomas. [] se indisponivel."""
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "explanation.md"
            if len(inputs) > 1:
                args = ["merge"]
                for i in inputs:
                    args += ["--input", i]
                args += ["explain", "--reasoner", self.reasoner, "-M", "inconsistency",
                         "--explanation", str(out)]
            else:
                args = ["explain", "--reasoner", self.reasoner, "-M", "inconsistency",
                        "--input", inputs[0], "--explanation", str(out)]
            try:
                self._robot(args)
            except Exception:
                return []
            if not out.exists():
                return []
            axioms = []
            for ln in out.read_text(encoding="utf-8", errors="replace").splitlines():
                s = ln.strip()
                # linhas de axioma em justificativas ROBOT costumam comecar com '-' ou numero
                m = re.match(r"^[-*\d.)\s]+(.*\S.*)$", s)
                if m and len(m.group(1)) > 3:
                    axioms.append(m.group(1).strip())
            return axioms
