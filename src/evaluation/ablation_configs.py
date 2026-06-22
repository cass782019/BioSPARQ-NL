"""Configuracoes nomeadas para estudo de ablacao formal."""

ABLATION_CONFIGS = {
    "full_pipeline": {},
    "no_ner": {"disable_ner": True},
    "no_fewshot": {"top_k_examples": 0},
    "no_schema": {"disable_schema": True},
    "no_validation": {"max_retries": 0},
    "zero_shot": {
        "disable_ner": True,
        "top_k_examples": 0,
        "disable_schema": True,
        "max_retries": 0,
    },
    # T2: comparacao controlada da camada semantica. t2_off e byte-identico ao
    # full_pipeline (enable_t2 default False); t2_on liga urn:inferred + hint D;
    # t2_semantic adiciona o loop vivo C->D (HermiT no retry de 0-resultados, F007+F008).
    "t2_off": {"enable_t2": False},
    "t2_on": {"enable_t2": True},
    "t2_semantic": {"enable_t2": True, "enable_semantic_check": True},
}

ABLATION_LABELS = {
    "full_pipeline": "Full Pipeline",
    "no_ner": "- NER",
    "no_fewshot": "- Few-shot",
    "no_schema": "- Schema",
    "no_validation": "- Validation",
    "zero_shot": "Zero-shot",
    "t2_off": "T2 OFF",
    "t2_on": "T2 ON",
    "t2_semantic": "T2 ON + Check",
}
