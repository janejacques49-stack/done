"""Interface de linha de comando do agente revisor de legendas."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from typing import List

from .config_loader import (
    DEFAULT_ACCENTS,
    DEFAULT_ES,
    DEFAULT_PTES,
    load_accent_map,
    load_pairs_file,
)
from .formatter import FormatConfig
from .glossary import filter_safe_ptes
from .pipeline import ReviewOptions, review_srt


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="legendas-pro",
        description="Revisa e profissionaliza legendas .srt em espanhol "
        "(fluxo CapCut -> revisão -> CapCut).",
    )
    p.add_argument("entrada", help="arquivo .srt exportado do CapCut "
                   "(use '-' para ler do stdin)")
    p.add_argument("-o", "--saida", help="arquivo .srt de saída "
                   "(padrão: <entrada>.revisado.srt)")
    p.add_argument("--modo", choices=["auto", "rules", "llm"], default="auto",
                   help="auto (LLM se houver chave; senão regras), "
                   "rules (só regras), llm (exige chave de API)")

    p.add_argument("--sem-invertida", action="store_true",
                   help="não inserir ¿ ¡ de abertura")
    p.add_argument("--sem-acentos", action="store_true",
                   help="não restaurar acentos")
    p.add_argument("--sem-glossario", action="store_true",
                   help="não aplicar o glossário ES")
    p.add_argument("--sem-capitalizar", action="store_true",
                   help="não capitalizar início de frase")
    p.add_argument("--corrigir-portugues", action="store_true",
                   help="trocar palavras em PT que vazaram (glossário PT->ES)")

    p.add_argument("--glossario-es", default=DEFAULT_ES)
    p.add_argument("--glossario-pt", default=DEFAULT_PTES)
    p.add_argument("--acentos", default=DEFAULT_ACCENTS)

    p.add_argument("--max-cpl", type=int, default=42,
                   help="máx. caracteres por linha (padrão 42)")
    p.add_argument("--max-linhas", type=int, default=2,
                   help="máx. linhas por bloco (padrão 2)")
    p.add_argument("--max-cps", type=float, default=17.0,
                   help="máx. caracteres por segundo (padrão 17)")

    p.add_argument("--provedor", choices=["openai", "anthropic"], default=None)
    p.add_argument("--modelo", default=None, help="modelo do LLM")
    p.add_argument("-q", "--silencioso", action="store_true",
                   help="não imprimir o relatório")
    return p


def _print_report(result, used_llm: bool, out_path: str) -> None:
    rep = result.report
    motor = "LLM" if used_llm else "regras"
    print(f"\n  Motor de revisão: {motor}", file=sys.stderr)
    print(f"  Blocos: {rep.total} | Alterados: {rep.changed}", file=sys.stderr)
    print(f"  Saída: {out_path}", file=sys.stderr)

    if rep.warnings:
        counts = Counter(w.kind for w in rep.warnings)
        resumo = ", ".join(f"{k}: {v}" for k, v in counts.items())
        print(f"\n  Avisos ({len(rep.warnings)}): {resumo}", file=sys.stderr)
        for w in rep.warnings[:20]:
            print(f"   - bloco {w.index} [{w.kind}] {w.detail}",
                  file=sys.stderr)
        if len(rep.warnings) > 20:
            print(f"   ... e mais {len(rep.warnings) - 20} aviso(s).",
                  file=sys.stderr)
    else:
        print("\n  Sem avisos de boas práticas.", file=sys.stderr)


def main(argv: List[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.entrada == "-":
        content = sys.stdin.read()
        out_path = args.saida or "-"
    else:
        with open(args.entrada, "r", encoding="utf-8") as fh:
            content = fh.read()
        if args.saida:
            out_path = args.saida
        else:
            base = args.entrada
            if base.lower().endswith(".srt"):
                base = base[:-4]
            out_path = f"{base}.revisado.srt"

    ptes = filter_safe_ptes(load_pairs_file(args.glossario_pt))

    opts = ReviewOptions(
        mode=args.modo,
        es_pairs=load_pairs_file(args.glossario_es),
        ptes_pairs=ptes,
        accent_map=load_accent_map(args.acentos),
        add_inverted=not args.sem_invertida,
        capitalize=not args.sem_capitalizar,
        restore_accents=not args.sem_acentos,
        apply_glossary_es=not args.sem_glossario,
        corrigir_portugues=args.corrigir_portugues,
        fmt=FormatConfig(
            max_cpl=args.max_cpl,
            max_lines=args.max_linhas,
            max_cps=args.max_cps,
        ),
        llm_provider=args.provedor,
        llm_model=args.modelo,
    )

    try:
        result = review_srt(content, opts)
    except Exception as exc:  # erro amigável (ex.: modo llm sem chave)
        print(f"Erro: {exc}", file=sys.stderr)
        if args.modo == "llm":
            print("Defina OPENAI_API_KEY ou ANTHROPIC_API_KEY, ou use "
                  "--modo rules.", file=sys.stderr)
        return 1

    if out_path == "-":
        sys.stdout.write(result.srt_text)
    else:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(result.srt_text)

    if not args.silencioso:
        _print_report(result, result.used_llm, out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
