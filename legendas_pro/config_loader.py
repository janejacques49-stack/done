"""Carrega os arquivos de configuração padrão do pacote."""

from __future__ import annotations

import os
from typing import Dict, List, Tuple

from .glossary import parse_pairs

_CONFIG_DIR = os.path.join(os.path.dirname(__file__), "config")

DEFAULT_ES = os.path.join(_CONFIG_DIR, "glossary_es.txt")
DEFAULT_PTES = os.path.join(_CONFIG_DIR, "glossary_ptes.txt")
DEFAULT_ACCENTS = os.path.join(_CONFIG_DIR, "accents_es.txt")


def load_pairs_file(path: str) -> List[Tuple[str, str]]:
    if not path or not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as fh:
        return parse_pairs(fh.read())


def load_accent_map(path: str) -> Dict[str, str]:
    return {l: r for l, r in load_pairs_file(path)}
