"""legendas_pro - Agente revisor de legendas SRT em espanhol.

Pipeline de revisão para legendas exportadas do CapCut:
limpa, profissionaliza e devolve um .srt pronto para reimportar.
"""

__version__ = "1.0.0"

from .srt import Cue, parse_srt, dump_srt  # noqa: F401
from .pipeline import review_srt, ReviewOptions, ReviewResult  # noqa: F401
