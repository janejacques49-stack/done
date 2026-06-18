"""Requebra de linhas e checagem de boas práticas de legendagem.

Não alteramos os tempos (eles vêm do CapCut), apenas reorganizamos o texto
em até ``max_lines`` linhas com no máximo ``max_cpl`` caracteres, e geramos
um relatório de avisos (velocidade de leitura, linha longa, etc.).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class FormatConfig:
    max_cpl: int = 42  # caracteres por linha
    max_lines: int = 2
    max_cps: float = 17.0  # caracteres por segundo (velocidade de leitura)
    min_duration_ms: int = 800
    max_duration_ms: int = 7000


@dataclass
class Warning:
    index: int
    kind: str
    detail: str


@dataclass
class Report:
    warnings: List[Warning] = field(default_factory=list)
    changed: int = 0
    total: int = 0

    def add(self, index: int, kind: str, detail: str) -> None:
        self.warnings.append(Warning(index, kind, detail))


def _balance_two_lines(words: List[str], max_cpl: int) -> List[str]:
    """Divide as palavras em 2 linhas o mais equilibradas possível."""

    best = None
    for i in range(1, len(words)):
        line1 = " ".join(words[:i])
        line2 = " ".join(words[i:])
        cost = max(len(line1), len(line2))
        over = max(0, len(line1) - max_cpl) + max(0, len(line2) - max_cpl)
        key = (over, cost)
        if best is None or key < best[0]:
            best = (key, [line1, line2])
    return best[1] if best else [" ".join(words)]


def wrap_text(text: str, cfg: FormatConfig) -> str:
    """Reorganiza ``text`` (uma string) em linhas conforme a configuração."""

    text = " ".join(text.split())  # achata para requebrar
    if not text:
        return text
    if len(text) <= cfg.max_cpl:
        return text

    words = text.split()
    if cfg.max_lines == 2:
        lines = _balance_two_lines(words, cfg.max_cpl)
        if all(len(l) <= cfg.max_cpl for l in lines):
            return "\n".join(lines)

    # Preenchimento guloso (para >2 linhas ou quando não coube em 2).
    lines: List[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= cfg.max_cpl or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return "\n".join(lines)


def check_cue(index: int, text: str, duration_ms: int, cfg: FormatConfig,
              report: Report) -> None:
    """Adiciona avisos de boas práticas para um bloco já formatado."""

    plain = text.replace("\n", " ")
    n_lines = len(text.split("\n"))

    if n_lines > cfg.max_lines:
        report.add(index, "linhas", f"{n_lines} linhas (máx. {cfg.max_lines})")

    for line in text.split("\n"):
        if len(line) > cfg.max_cpl:
            report.add(index, "linha_longa",
                       f"{len(line)} caracteres: {line!r}")

    if duration_ms > 0:
        cps = len(plain) / (duration_ms / 1000.0)
        if cps > cfg.max_cps:
            report.add(index, "rapida",
                       f"{cps:.1f} caracteres/s (máx. {cfg.max_cps:.0f})")

    if 0 < duration_ms < cfg.min_duration_ms:
        report.add(index, "curta", f"{duration_ms} ms de duração")
    if duration_ms > cfg.max_duration_ms:
        report.add(index, "longa", f"{duration_ms} ms de duração")
