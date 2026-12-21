import pytest

from transcritor.textutil import (
    clean_text,
    is_duplicate,
    is_empty_text,
    is_hallucination,
    normalize_for_dedup,
    parse_json_object,
    similarity,
)


def test_normalize_for_dedup():
    assert normalize_for_dedup("  Olá, PESSOAL!! Tudo bem? ") == "ola pessoal tudo bem"
    assert normalize_for_dedup("Ação — coração") == "acao coracao"


def test_clean_text():
    assert clean_text("  bom   dia \n pessoal  ") == "bom dia pessoal"


def test_empty_text():
    assert is_empty_text("")
    assert is_empty_text("   ")
    assert is_empty_text("...?! —")
    assert not is_empty_text("oi")


def test_hallucinations():
    assert is_hallucination("Se inscreva no canal!")
    assert is_hallucination("LEGENDAS PELA COMUNIDADE")
    assert is_hallucination("Obrigado por assistir.")
    assert not is_hallucination("Vou assistir o jogo hoje")


def test_similarity_ignores_accents_and_punctuation():
    assert similarity("Olá, pessoal!", "ola pessoal") == 1.0
    assert similarity("bom dia pessoal", "tudo bem") < 0.5


def test_is_duplicate_threshold():
    existing = ["Bom dia, pessoal!"]
    assert is_duplicate("bom dia pessoal", existing, 0.82)
    assert not is_duplicate("outra fala completamente diferente", existing, 0.82)
    assert not is_duplicate("", existing, 0.0)


def test_parse_json_object_plain():
    assert parse_json_object('{"resumo": "ok"}') == {"resumo": "ok"}


def test_parse_json_object_fenced_and_with_noise():
    content = 'Claro!\n```json\n{"resumo": "com acento ç"}\n```\nFim.'
    assert parse_json_object(content) == {"resumo": "com acento ç"}


def test_parse_json_object_only_braces():
    assert parse_json_object('blá blá {"a": 1} blá') == {"a": 1}


@pytest.mark.parametrize("content", ["", "sem json", "[1, 2]", "{quebrado}"])
def test_parse_json_object_invalid(content):
    with pytest.raises(ValueError):
        parse_json_object(content)
