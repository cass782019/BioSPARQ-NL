"""Rede de regressão para src.pipeline.ner.scispacy_backend._is_noise.

Gerado por Reversa Feature 001 (rede de regressão para `_fix_common_errors`
e `_is_noise`). Cobre as 5 categorias de descarte da função em
src/pipeline/ner/scispacy_backend.py:52-63 (texto vazio, len<4, stopword
em _NER_STOPWORDS, sem alfanuméricos, alpha_ratio<0.5), além de cenários
negativos garantindo que termos biomédicos canônicos NÃO sejam classificados
como ruído.

Não depende de scispaCy nem de en_core_sci_sm: _is_noise é função
módulo-nível pura (sem self._nlp).
"""

from src.pipeline.ner.scispacy_backend import _is_noise


def test_is_noise_empty_or_whitespace():
    """Categoria 1: texto vazio ou só whitespace é noise."""
    assert _is_noise("") is True
    # "   " após .lower().strip(" .,;:'\"!?()[]") = "" → len 0 < 4 → True
    assert _is_noise("   ") is True
    # "\t\n" não é strippado (não está na lista de strip), mas len = 2 < 4 → True
    assert _is_noise("\t\n") is True


def test_is_noise_too_short():
    """Categoria 2: len(normalized) < 4 é noise."""
    assert _is_noise("abc") is True   # len 3
    assert _is_noise("de") is True    # len 2
    assert _is_noise("x") is True     # len 1
    # 4 chars não-stopword, não-pontuação: passa
    assert _is_noise("rare") is False


def test_is_noise_stopword_pt():
    """Categoria 3 (PT): termos PT em _NER_STOPWORDS são noise."""
    assert _is_noise("quais") is True
    assert _is_noise("doenças") is True
    assert _is_noise("sintomas") is True
    assert _is_noise("para") is True
    assert _is_noise("todas") is True
    # Negativo: PT 5-char não-stopword
    assert _is_noise("febre") is False


def test_is_noise_stopword_en():
    """Categoria 3 (EN): termos EN em _NER_STOPWORDS são noise."""
    assert _is_noise("which") is True
    assert _is_noise("diseases") is True
    assert _is_noise("symptoms") is True
    assert _is_noise("with") is True
    assert _is_noise("have") is True
    # Negativo: EN 5-char não-stopword
    assert _is_noise("fever") is False


def test_is_noise_ontology_term():
    """Categoria 3 (ontologia): nomes de ontologias são noise (após lower)."""
    # Casing é normalizado pelo .lower() interno
    assert _is_noise("DOID") is True       # → "doid" ∈ stopwords
    assert _is_noise("hpoa") is True
    assert _is_noise("ontology") is True
    assert _is_noise("database") is True


def test_is_noise_only_punctuation():
    """Categoria 4: sem caracteres alfanuméricos (mas não strippados) é noise."""
    # Caracteres NÃO removidos pelo strip (hífen, hash, plus) e sem alnum
    assert _is_noise("----") is True
    assert _is_noise("####") is True
    assert _is_noise("+++++") is True


def test_is_noise_low_alpha_ratio():
    """Categoria 5: alpha_ratio estrito < 0.5 é noise; == 0.5 não é."""
    # "12345" len 5, 0 letras / 5 = 0.0 < 0.5 → noise
    assert _is_noise("12345") is True
    # "ab1234" len 6, 2 letras / 6 ≈ 0.333 < 0.5 → noise
    assert _is_noise("ab1234") is True
    # "a1b2c3" len 6, 3 letras / 6 = 0.5 → NÃO < 0.5 → não é noise
    assert _is_noise("a1b2c3") is False


def test_is_noise_real_biomedical_terms_pass():
    """Sanity check: termos biomédicos canônicos do domínio NÃO são noise."""
    assert _is_noise("Marfan") is False
    assert _is_noise("asthma") is False
    assert _is_noise("hypertension") is False
    assert _is_noise("diabetes") is False
    assert _is_noise("fever") is False
