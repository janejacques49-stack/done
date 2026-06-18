"""Agente opcional baseado em LLM.

Quando há uma chave de API disponível (OPENAI_API_KEY ou ANTHROPIC_API_KEY),
o agente reescreve o espanhol de forma profissional respeitando o glossário,
o número de blocos e os tempos. Usa apenas a biblioteca padrão (urllib).

Se algo falhar, lança ``LLMError`` e o pipeline cai no modo de regras.
"""

from __future__ import annotations

import json
import os
import urllib.request
import urllib.error
from typing import List, Optional, Tuple


class LLMError(RuntimeError):
    pass


def detect_provider() -> Optional[str]:
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic"
    return None


def _build_system_prompt(glossary_pairs: List[Tuple[str, str]],
                         max_cpl: int) -> str:
    glos = "\n".join(f"- {l} -> {r}" for l, r in glossary_pairs)
    return (
        "Eres un revisor profesional de subtítulos en ESPAÑOL LATINO "
        "(trato de 'ustedes'). El contenido es un curso de artesanía en yeso "
        "y velas aromáticas. Recibirás una lista JSON de bloques de subtítulo "
        "(cada uno con 'id' y 'text') transcritos automáticamente desde "
        "CapCut, que pueden tener errores de transcripción, falta de "
        "acentos, falta de signos de apertura (¿ ¡), mayúsculas incorrectas "
        "y palabras en portugués que se colaron.\n\n"
        "Tu tarea: devolver el MISMO número de bloques con el MISMO 'id', "
        "corrigiendo el texto para que sea profesional y natural:\n"
        "- Ortografía, acentos y puntuación correctos.\n"
        "- Signos de interrogación/exclamación de apertura y cierre (¿? ¡!).\n"
        "- Mayúscula al inicio de cada frase.\n"
        "- Tono claro y natural para un curso, sin cambiar el significado.\n"
        "- Traduce al español cualquier palabra que haya quedado en "
        "portugués.\n"
        "- NO unas ni dividas bloques. NO cambies los tiempos. Mantén el "
        "texto de cada bloque corto (idealmente hasta 2 líneas de "
        f"~{max_cpl} caracteres; usa '\\n' para separar líneas).\n"
        "- Respeta SIEMPRE este glosario de términos preferidos:\n"
        f"{glos}\n\n"
        "Responde EXCLUSIVAMENTE con un JSON válido: una lista de objetos "
        '{"id": <int>, "text": "<texto corregido>"}. Sin explicaciones.'
    )


def _http_post(url: str, headers: dict, payload: dict, timeout: int) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:  # pragma: no cover - rede
        body = exc.read().decode("utf-8", "replace")
        raise LLMError(f"HTTP {exc.code}: {body[:500]}") from exc
    except urllib.error.URLError as exc:  # pragma: no cover - rede
        raise LLMError(f"Falha de conexão: {exc}") from exc


def _extract_json_array(text: str) -> list:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1:
        raise LLMError("Resposta sem JSON reconhecível.")
    return json.loads(text[start : end + 1])


def _call_openai(system: str, user: str, model: str, timeout: int) -> str:
    key = os.environ["OPENAI_API_KEY"]
    base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    resp = _http_post(f"{base}/chat/completions", headers, payload, timeout)
    return resp["choices"][0]["message"]["content"]


def _call_anthropic(system: str, user: str, model: str, timeout: int) -> str:
    key = os.environ["ANTHROPIC_API_KEY"]
    payload = {
        "model": model,
        "max_tokens": 4096,
        "temperature": 0.2,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    headers = {
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    resp = _http_post("https://api.anthropic.com/v1/messages", headers,
                      payload, timeout)
    return resp["content"][0]["text"]


def review_with_llm(
    items: List[Tuple[int, str]],
    glossary_pairs: List[Tuple[str, str]],
    provider: Optional[str] = None,
    model: Optional[str] = None,
    max_cpl: int = 42,
    batch_size: int = 40,
    timeout: int = 120,
) -> dict:
    """Revisa ``items`` (id, texto) e devolve ``{id: texto_corrigido}``."""

    provider = provider or detect_provider()
    if not provider:
        raise LLMError("Nenhuma chave de API encontrada.")

    if provider == "openai":
        model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    elif provider == "anthropic":
        model = model or os.getenv(
            "ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"
        )
    else:
        raise LLMError(f"Provedor desconhecido: {provider}")

    system = _build_system_prompt(glossary_pairs, max_cpl)
    result: dict = {}

    for start in range(0, len(items), batch_size):
        batch = items[start : start + batch_size]
        user = json.dumps(
            [{"id": i, "text": t} for i, t in batch], ensure_ascii=False
        )
        if provider == "openai":
            raw = _call_openai(system, user, model, timeout)
        else:
            raw = _call_anthropic(system, user, model, timeout)

        for obj in _extract_json_array(raw):
            try:
                result[int(obj["id"])] = str(obj["text"])
            except (KeyError, ValueError, TypeError):
                continue

    return result
