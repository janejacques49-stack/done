"""Regras específicas do espanhol.

- Pontuação invertida (¿ … ? / ¡ … !), exigida em espanhol formal.
- Capitalização de início de frase.
- Restauração de acentos comuns (lista conservadora e configurável).

Tudo opera no documento inteiro (frases podem atravessar vários blocos),
usando ``SEP`` como marcador de fronteira entre blocos.
"""

from __future__ import annotations

import re
from typing import Dict

# Marcador de fronteira de bloco (tratado como espaço para fins de frase).
SEP = "\x00"
# Sentinela para proteger reticências durante o processamento de frases.
_ELL = "\x01"

# Símbolos que podem abrir uma frase antes da primeira letra real.
_OPENERS = set(' \t\n«»"\'“”‘’¿¡(-–—' + SEP)

_TERM_SPLIT_RE = re.compile(r"([.?!]+)")
_FIRST_ALPHA_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]")


def _split_prefix(body: str):
    """Separa o prefixo de abertura (espaços/símbolos) do núcleo da frase."""

    i = 0
    while i < len(body) and body[i] in _OPENERS:
        i += 1
    return body[:i], body[i:]


def _capitalize_core(core: str) -> str:
    m = _FIRST_ALPHA_RE.search(core)
    if not m:
        return core
    pos = m.start()
    return core[:pos] + core[pos].upper() + core[pos + 1 :]


def process_sentences(
    text: str, add_inverted: bool = True, capitalize: bool = True
) -> str:
    """Adiciona pontuação invertida e capitaliza o início de cada frase."""

    if not text:
        return text

    protected = text.replace("...", _ELL)
    tokens = _TERM_SPLIT_RE.split(protected)

    out = []
    for i in range(0, len(tokens), 2):
        body = tokens[i]
        term = tokens[i + 1] if i + 1 < len(tokens) else ""

        prefix, core = _split_prefix(body)

        if core:
            mark = None
            if add_inverted and term:
                if "?" in term and not core.startswith("¿"):
                    mark = "¿"
                elif "!" in term and not core.startswith("¡"):
                    mark = "¡"
            if mark:
                # Ao abrir interrogação/exclamação, capitaliza a 1ª letra.
                core = mark + _capitalize_core(core)
            elif capitalize:
                core = _capitalize_core(core)

        out.append(prefix + core + term)

    result = "".join(out)
    result = result.replace(_ELL, "...")
    # Remove espaço logo após marca de abertura, se houver.
    result = re.sub(r"¿[ \t]+", "¿", result)
    result = re.sub(r"¡[ \t]+", "¡", result)
    return result


def _replacement_for(match: "re.Match", repl: str) -> str:
    word = match.group(0)
    if word.isupper() and len(word) > 1:
        return repl.upper()
    if word[:1].isupper():
        return repl[:1].upper() + repl[1:]
    return repl


def restore_accents(text: str, accent_map: Dict[str, str]) -> str:
    """Substitui formas sem acento por suas formas acentuadas (lista fixa)."""

    if not accent_map or not text:
        return text

    # Ordena por tamanho decrescente para casar expressões antes de palavras.
    keys = sorted(accent_map.keys(), key=len, reverse=True)
    pattern = re.compile(
        r"(?<!\w)(" + "|".join(re.escape(k) for k in keys) + r")(?!\w)",
        re.IGNORECASE | re.UNICODE,
    )
    lookup = {k.lower(): v for k, v in accent_map.items()}

    def _sub(m: "re.Match") -> str:
        return _replacement_for(m, lookup[m.group(0).lower()])

    return pattern.sub(_sub, text)
