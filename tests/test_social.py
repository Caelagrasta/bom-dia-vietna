from pathlib import Path

import pytest

from bdv.config import load_config
from bdv.notes import load_notes
from bdv.social import instagram_caption, message
from conftest import make_note

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def cfg():
    return load_config(PROJECT_ROOT)


def one_note(tmp_path, **kwargs):
    notes = tmp_path / "n"
    notes.mkdir(parents=True)
    kwargs.setdefault("date", "2026-12-01")
    kwargs.setdefault("slug", "nem-tudo-era-italiano")
    kwargs.setdefault("title", "Nem tudo era italiano")
    kwargs.setdefault("body", "Lendo o livro *nem tudo era italiano*, percebe-se a coincidência. Segunda frase.")
    kwargs.setdefault("excerpt", "Segunda frase.")
    make_note(notes, **kwargs)
    return load_notes(notes)[0]


def test_message(tmp_path, cfg):
    assert message(one_note(tmp_path), cfg) == (
        "Nem tudo era italiano\n"
        "Nota de 1/XII/2026, de Caetano Lagrasta Neto\n"
        "\n"
        "\"Lendo o livro nem tudo era italiano, percebe-se a coincidência.\"\n"
        "\n"
        "Leia a nota inteira:\n"
        "https://bomdiavietna.blog.br/2026/12/01/nem-tudo-era-italiano/"
    )


def test_message_with_an_opening_that_already_has_quotes(tmp_path, cfg):
    note = one_note(tmp_path, body='O "olho da rua" é o destino. Segunda frase.')
    assert '\n"O "olho da rua" é o destino."\n' in message(note, cfg)   # the author's quotes are left as written


def test_message_marks_a_cut_opening(tmp_path, cfg):
    body = "palavra " * 100
    text = message(one_note(tmp_path, body=body, excerpt="palavra"), cfg)
    assert ' [...]"\n' in text


def test_instagram_caption(tmp_path, cfg):
    assert instagram_caption(one_note(tmp_path), cfg) == (
        "Nem tudo era italiano\n"
        "Nota de 1/XII/2026, de Caetano Lagrasta Neto\n"
        "\n"
        "Leia a nota inteira em bomdiavietna.blog.br (link na bio)."
    )
