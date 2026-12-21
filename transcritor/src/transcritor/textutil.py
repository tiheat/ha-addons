"""Normalizacao de texto, deduplicacao, blocklist e parse de JSON do LLM."""

from __future__ import annotations

import difflib
import json
import re
import unicodedata
from collections.abc import Iterable

# Alucinacoes classicas de STT em pt-BR (comparadas sem acento/pontuacao).
HALLUCINATIONS = (
    "se inscreva no canal",
    "se inscreve no canal",
    "inscreva se no canal",
    "legendas pela comunidade",
    "obrigado por assistir",
    "obrigada por assistir",
)

_SPACES_RE = re.compile(r"\s+")


def normalize_for_dedup(text: str) -> str:
    """Minusculas, sem acento e sem pontuacao, palavras separadas por espaco."""
    decomposed = unicodedata.normalize("NFKD", text)
    no_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    lowered = no_accents.lower()
    cleaned = "".join(ch if ch.isalnum() else " " for ch in lowered)
    return _SPACES_RE.sub(" ", cleaned).strip()


def clean_text(text: str) -> str:
    """Remove espacos extras das pontas e do meio, preservando pontuacao."""
    return _SPACES_RE.sub(" ", text).strip()


def is_empty_text(text: str) -> bool:
    """Vazio ou so pontuacao/simbolos (nenhum caractere alfanumerico)."""
    return not any(ch.isalnum() for ch in text)


def is_hallucination(text: str) -> bool:
    normalized = normalize_for_dedup(text)
    if not normalized:
        return False
    return any(phrase in normalized for phrase in HALLUCINATIONS)


def similarity(a: str, b: str) -> float:
    norm_a = normalize_for_dedup(a)
    norm_b = normalize_for_dedup(b)
    if not norm_a or not norm_b:
        return 0.0
    return difflib.SequenceMatcher(None, norm_a, norm_b).ratio()


def is_duplicate(
    text: str, existing_texts: Iterable[str], threshold: float
) -> bool:
    norm = normalize_for_dedup(text)
    if not norm:
        return False
    return any(similarity(norm, other) >= threshold for other in existing_texts)


def parse_json_object(content: str) -> dict:
    """Extrai o objeto JSON da resposta do LLM, com ou sem cerca markdown."""
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("resposta do LLM nao contem um objeto JSON") from None
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON invalido na resposta do LLM: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("resposta do LLM nao e um objeto JSON")
    return parsed
