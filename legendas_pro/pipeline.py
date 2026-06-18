"""Orquestra a revisão completa de um SRT em espanhol."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .cleaner import clean_text, normalize_unicode
from .formatter import FormatConfig, Report, check_cue, wrap_text
from .glossary import build_replacer
from .spanish import SEP, process_sentences, restore_accents
from .srt import Cue, dump_srt, parse_srt


@dataclass
class ReviewOptions:
    mode: str = "auto"  # "rules" | "llm" | "auto"
    es_pairs: List[Tuple[str, str]] = field(default_factory=list)
    ptes_pairs: List[Tuple[str, str]] = field(default_factory=list)
    accent_map: Dict[str, str] = field(default_factory=dict)

    add_inverted: bool = True
    capitalize: bool = True
    restore_accents: bool = True
    apply_glossary_es: bool = True
    corrigir_portugues: bool = False
    fix_stutter: bool = True

    fmt: FormatConfig = field(default_factory=FormatConfig)

    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None


@dataclass
class ReviewResult:
    srt_text: str
    report: Report
    used_llm: bool
    cues: List[Cue]


def _rule_based_texts(cues: List[Cue], opts: ReviewOptions) -> List[str]:
    """Aplica todas as regras determinísticas e devolve o texto por bloco."""

    cleaned = [
        clean_text(c.text.replace("\n", " "), fix_stutter=opts.fix_stutter)
        for c in cues
    ]
    joined = SEP.join(cleaned)

    if opts.apply_glossary_es and opts.es_pairs:
        joined, _ = build_replacer(opts.es_pairs)(joined)
    if opts.corrigir_portugues and opts.ptes_pairs:
        joined, _ = build_replacer(opts.ptes_pairs)(joined)
    if opts.restore_accents and opts.accent_map:
        joined = restore_accents(joined, opts.accent_map)

    # Capitalização no documento inteiro (frases podem cruzar blocos);
    # só capitaliza após pontuação final de verdade.
    joined = process_sentences(
        joined, add_inverted=False, capitalize=opts.capitalize
    )

    parts = joined.split(SEP)
    if len(parts) == len(cues) and opts.add_inverted:
        # Pontuação invertida confinada a cada bloco, para não "saltar" para
        # blocos anteriores quando falta pontuação final na transcrição.
        parts = [
            process_sentences(p, add_inverted=True, capitalize=False)
            for p in parts
        ]
    if len(parts) != len(cues):
        # Salvaguarda: se algo desalinhou, processa bloco a bloco.
        parts = [
            process_sentences(
                clean_text(c.text.replace("\n", " "), opts.fix_stutter),
                add_inverted=opts.add_inverted,
                capitalize=opts.capitalize,
            )
            for c in cues
        ]
    return [p.strip() for p in parts]


def review_srt(content: str, opts: Optional[ReviewOptions] = None
               ) -> ReviewResult:
    opts = opts or ReviewOptions()
    cues = parse_srt(content)
    report = Report(total=len(cues))

    used_llm = False
    texts: List[str]

    if opts.mode in ("llm", "auto"):
        try:
            from .llm import detect_provider, review_with_llm, LLMError

            provider = opts.llm_provider or detect_provider()
            if provider:
                items = [
                    (c.index, c.text.replace("\n", " ").strip()) for c in cues
                ]
                glos = list(opts.es_pairs) + list(opts.ptes_pairs)
                mapping = review_with_llm(
                    items,
                    glossary_pairs=glos,
                    provider=provider,
                    model=opts.llm_model,
                    max_cpl=opts.fmt.max_cpl,
                )
                texts = [
                    normalize_unicode(
                        mapping.get(c.index, c.text.replace("\n", " "))
                    ).strip()
                    for c in cues
                ]
                used_llm = True
            elif opts.mode == "llm":
                raise LLMError("Modo LLM pedido, mas sem chave de API.")
            else:
                texts = _rule_based_texts(cues, opts)
        except Exception as exc:  # cai para regras no modo auto
            if opts.mode == "llm":
                raise
            report.add(0, "llm", f"LLM indisponível, usando regras: {exc}")
            texts = _rule_based_texts(cues, opts)
    else:
        texts = _rule_based_texts(cues, opts)

    for cue, new_text in zip(cues, texts):
        wrapped = wrap_text(new_text, opts.fmt) if new_text else ""
        if wrapped != cue.text:
            report.changed += 1
        cue.text = wrapped
        check_cue(cue.index, wrapped, cue.duration_ms, opts.fmt, report)

    return ReviewResult(
        srt_text=dump_srt(cues),
        report=report,
        used_llm=used_llm,
        cues=cues,
    )
