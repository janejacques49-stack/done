"""Parser e serializador de arquivos SRT.

Preserva fielmente os tempos de cada bloco (cue). O CapCut gera um bloco
por trecho, então só mexemos no texto e nunca nos timestamps.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

# Aceita "," ou "." como separador de milissegundos (CapCut às vezes usa ".").
_TIME_RE = re.compile(
    r"(?P<h>\d{1,2}):(?P<m>\d{2}):(?P<s>\d{2})[,.](?P<ms>\d{1,3})"
)
_ARROW_RE = re.compile(
    r"(?P<start>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*"
    r"(?P<end>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})"
    r"(?P<rest>.*)?"
)


@dataclass
class Cue:
    """Um bloco de legenda."""

    index: int
    start_ms: int
    end_ms: int
    text: str  # pode conter "\n" para múltiplas linhas
    rest: str = ""  # coordenadas extras de posição (raras), preservadas

    @property
    def duration_ms(self) -> int:
        return max(0, self.end_ms - self.start_ms)

    @property
    def lines(self) -> List[str]:
        return self.text.split("\n") if self.text else []


def _time_to_ms(value: str) -> int:
    m = _TIME_RE.match(value.strip())
    if not m:
        raise ValueError(f"Timestamp inválido: {value!r}")
    ms = m.group("ms")
    ms = (ms + "000")[:3]  # normaliza para 3 dígitos
    return (
        int(m.group("h")) * 3_600_000
        + int(m.group("m")) * 60_000
        + int(m.group("s")) * 1_000
        + int(ms)
    )


def _ms_to_time(ms: int) -> str:
    ms = max(0, int(ms))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1_000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_srt(content: str) -> List[Cue]:
    """Converte o texto de um .srt em uma lista de ``Cue``."""

    content = content.replace("\r\n", "\n").replace("\r", "\n")
    content = content.lstrip("\ufeff")  # remove BOM
    # Divide em blocos separados por uma ou mais linhas em branco.
    blocks = re.split(r"\n[ \t]*\n", content.strip())

    cues: List[Cue] = []
    auto_index = 0
    for block in blocks:
        if not block.strip():
            continue
        lines = block.split("\n")

        idx_line = 0
        index = None
        # A primeira linha pode ser o número do bloco.
        if lines and lines[0].strip().isdigit() and "-->" not in lines[0]:
            index = int(lines[0].strip())
            idx_line = 1

        if idx_line >= len(lines):
            continue
        arrow = _ARROW_RE.search(lines[idx_line])
        if not arrow:
            # Bloco sem timestamp: ignora silenciosamente.
            continue

        start_ms = _time_to_ms(arrow.group("start"))
        end_ms = _time_to_ms(arrow.group("end"))
        rest = (arrow.group("rest") or "").strip()

        text = "\n".join(lines[idx_line + 1 :]).strip("\n")
        auto_index += 1
        cues.append(
            Cue(
                index=index if index is not None else auto_index,
                start_ms=start_ms,
                end_ms=end_ms,
                text=text,
                rest=rest,
            )
        )
    return cues


def dump_srt(cues: List[Cue], renumber: bool = True) -> str:
    """Serializa de volta para o formato .srt (compatível com CapCut)."""

    parts: List[str] = []
    for i, cue in enumerate(cues, start=1):
        idx = i if renumber else cue.index
        arrow = f"{_ms_to_time(cue.start_ms)} --> {_ms_to_time(cue.end_ms)}"
        if cue.rest:
            arrow += f" {cue.rest}"
        parts.append(f"{idx}\n{arrow}\n{cue.text}".rstrip())
    # Linha em branco entre blocos + newline final.
    return "\n\n".join(parts) + "\n"
