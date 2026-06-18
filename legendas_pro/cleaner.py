"""Limpeza genérica de texto (independente de idioma).

Corrige espaçamento, pontuação duplicada, reticências, gaguejos de
transcrição e outros ruídos típicos de legendas geradas automaticamente.
"""

from __future__ import annotations

import re

# Caracteres invisíveis / problemáticos que o CapCut às vezes injeta.
_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff\u00a0"), None)
_NBSP = "\u00a0"

_MULTISPACE_RE = re.compile(r"[ \t]{2,}")
# Espaço antes de pontuação final/intermediária.
_SPACE_BEFORE_PUNCT_RE = re.compile(r"[ \t]+([,.;:!?])")
# Falta de espaço depois de pontuação (sem quebrar números e reticências).
_NO_SPACE_AFTER_PUNCT_RE = re.compile(r"([,;:])(?=[^\s\d])")
# Reticências: 3+ pontos -> "..."; também normaliza o caractere "…".
_ELLIPSIS_RE = re.compile(r"\.{3,}")
_DOTS_4PLUS = re.compile(r"\.{4,}")
# Pontuação repetida (?? !! ,, ..).
_REPEAT_PUNCT_RE = re.compile(r"([!?,;:])\1+")
# Palavra repetida imediatamente (gaguejo): "que que", "de de".
_STUTTER_RE = re.compile(
    r"\b([a-záéíóúüñ]{1,4})\b(?:[ \t]+\1\b)+", re.IGNORECASE
)
# Hífen de diálogo no início ("- texto" / "– texto" / "—texto").
_DIALOGUE_DASH_RE = re.compile(r"^\s*[-–—]\s*")


def normalize_unicode(text: str) -> str:
    """Remove caracteres invisíveis e troca NBSP por espaço normal."""

    text = text.replace(_NBSP, " ")
    return text.translate(_INVISIBLE)


def clean_text(text: str, fix_stutter: bool = True) -> str:
    """Aplica as correções genéricas a uma linha/bloco de texto."""

    if not text:
        return text

    text = normalize_unicode(text)
    text = text.replace("…", "...")

    # Reduz qualquer sequência de 4+ pontos para reticências de 3.
    text = _DOTS_4PLUS.sub("...", text)

    if fix_stutter:
        text = _STUTTER_RE.sub(r"\1", text)

    # Pontuação repetida -> uma só (preserva reticências, tratadas acima).
    text = _REPEAT_PUNCT_RE.sub(r"\1", text)

    # Espaçamento ao redor da pontuação.
    text = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = _NO_SPACE_AFTER_PUNCT_RE.sub(r"\1 ", text)

    # Garante espaço após "." e "?" "!" quando seguido de letra (não em "...").
    text = re.sub(r"([.!?])(?=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ¿¡])", r"\1 ", text)
    # Mas não deixar espaço dentro de "..."
    text = _ELLIPSIS_RE.sub("...", text)

    text = _MULTISPACE_RE.sub(" ", text)
    return text.strip()


def strip_dialogue_dash(line: str) -> str:
    return _DIALOGUE_DASH_RE.sub("", line)
