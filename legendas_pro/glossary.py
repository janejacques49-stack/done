"""Carregamento e aplicação de glossários.

Dois usos:
1. Glossário ES (variante -> forma preferida): padroniza o vocabulário do
   curso no espanhol já transcrito. Seguro, aplicado por padrão.
2. Glossário PT->ES: usado como contexto para o modo LLM e, opcionalmente,
   para corrigir palavras em português que vazaram para o áudio em espanhol
   (``corrigir_portugues``). Termos ambíguos (válidos em espanhol) são
   ignorados automaticamente para evitar trocas erradas.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

# Palavras que existem em PT e ES com sentidos diferentes: nunca trocar
# automaticamente no modo "corrigir português".
_AMBIGUOUS_PT = {
    "forma",
    "vela",
    "cera",
    "aula",
    "molde",
    "perfume",
    "aroma",
    "spray",
    "secador",
    "material",
    "curso",
    "detalle",
    "detalles",
}


def parse_pairs(content: str) -> List[Tuple[str, str]]:
    """Lê pares ``esquerda = direita`` ignorando comentários (#) e vazios."""

    pairs: List[Tuple[str, str]] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        left, right = line.split("=", 1)
        left, right = left.strip(), right.strip()
        if left and right:
            pairs.append((left, right))
    return pairs


def load_pairs(path: str) -> List[Tuple[str, str]]:
    with open(path, "r", encoding="utf-8") as fh:
        return parse_pairs(fh.read())


def _apply_capitalization(match_text: str, repl: str) -> str:
    if match_text.isupper() and len(match_text) > 1:
        return repl.upper()
    if match_text[:1].isupper():
        return repl[:1].upper() + repl[1:]
    return repl


def build_replacer(pairs: List[Tuple[str, str]]):
    """Cria uma função que aplica os pares (frases inteiras, sem acento ou
    com acento) preservando a capitalização original."""

    # Filtra pares triviais e ordena por tamanho (frases antes de palavras).
    clean = [(l, r) for l, r in pairs if l.lower() != r.lower()]
    clean.sort(key=lambda p: len(p[0]), reverse=True)
    if not clean:
        return lambda text: (text, 0)

    lookup: Dict[str, str] = {l.lower(): r for l, r in clean}
    pattern = re.compile(
        r"(?<!\w)(" + "|".join(re.escape(l) for l, _ in clean) + r")(?!\w)",
        re.IGNORECASE | re.UNICODE,
    )

    def replacer(text: str) -> Tuple[str, int]:
        count = 0

        def _sub(m: "re.Match") -> str:
            nonlocal count
            original = m.group(0)
            repl = lookup[original.lower()]
            count += 1
            return _apply_capitalization(original, repl)

        return pattern.sub(_sub, text), count

    return replacer


def filter_safe_ptes(pairs: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    """Remove do glossário PT->ES os termos ambíguos com o espanhol."""

    return [(l, r) for l, r in pairs if l.lower() not in _AMBIGUOUS_PT]
