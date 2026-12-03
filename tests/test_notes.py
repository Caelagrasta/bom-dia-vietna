from datetime import date

import pytest

from bdv.notes import NoteError, load_notes
from conftest import make_note


def test_loads_and_orders(notes_dir):
    make_note(notes_dir, date="2026-12-02", order=1, slug="b")
    make_note(notes_dir, date="2026-12-01", order=2, slug="a2")
    make_note(notes_dir, date="2026-12-01", order=1, slug="a1")
    assert [n.slug for n in load_notes(notes_dir)] == ["a1", "a2", "b"]


def test_fields_are_read(notes_dir):
    folder = make_note(notes_dir, title="Nem tudo era italiano", slug="nem-tudo-era-italiano")
    note = load_notes(notes_dir)[0]
    assert note.date == date(2026, 12, 1)
    assert note.order == 1
    assert note.title == "Nem tudo era italiano"
    assert note.excerpt == "Primeira frase da nota."
    assert note.body_md.strip() == "Primeira frase da nota. Segunda frase, com *itálico* no meio."
    assert note.source_dir == folder
    assert note.works == []


def test_url_path(notes_dir):
    make_note(notes_dir, date="2026-12-01", slug="nem-tudo-era-italiano")
    assert load_notes(notes_dir)[0].url_path == "/2026/12/01/nem-tudo-era-italiano/"


def test_plain_text_drops_markup_and_collapses_whitespace(notes_dir):
    make_note(notes_dir, body="Lendo o livro *nem tudo\nera italiano*, de Casé.\n\nSegundo parágrafo.",
              excerpt="Segundo parágrafo.")
    assert load_notes(notes_dir)[0].plain_text == "Lendo o livro nem tudo era italiano, de Casé. Segundo parágrafo."


def test_excerpt_must_be_literal(notes_dir):
    make_note(notes_dir, body="O voto não é poder.", excerpt="O voto é poder.")
    with pytest.raises(NoteError, match="excerpt"):
        load_notes(notes_dir)


def test_excerpt_ignores_italics_and_whitespace(notes_dir):
    make_note(notes_dir, body="Lendo o livro *nem tudo\nera italiano*, de Casé.",
              excerpt="Lendo o livro nem tudo era italiano, de Casé.")
    assert len(load_notes(notes_dir)) == 1


def test_duplicate_slug_same_day(notes_dir):
    make_note(notes_dir, folder="pasta-um", order=1, slug="mesmo")
    make_note(notes_dir, folder="pasta-dois", order=2, slug="mesmo")
    with pytest.raises(NoteError) as error:
        load_notes(notes_dir)
    assert "pasta-um" in str(error.value) and "pasta-dois" in str(error.value)


def test_duplicate_order_same_day(notes_dir):
    make_note(notes_dir, folder="pasta-um", order=1, slug="um")
    make_note(notes_dir, folder="pasta-dois", order=1, slug="dois")
    with pytest.raises(NoteError) as error:
        load_notes(notes_dir)
    assert "pasta-um" in str(error.value) and "pasta-dois" in str(error.value)


def test_same_slug_on_different_days_is_fine(notes_dir):
    make_note(notes_dir, date="2026-12-01", slug="mesmo")
    make_note(notes_dir, date="2026-12-02", slug="mesmo")
    assert len(load_notes(notes_dir)) == 2


@pytest.mark.parametrize("field", ["date", "order", "title", "slug", "excerpt"])
def test_missing_required_field(notes_dir, field):
    make_note(notes_dir, drop=(field,))
    with pytest.raises(NoteError, match=field):
        load_notes(notes_dir)


def test_error_names_the_folder(notes_dir):
    make_note(notes_dir, folder="pasta-com-defeito", drop=("title",))
    with pytest.raises(NoteError, match="pasta-com-defeito"):
        load_notes(notes_dir)


def test_slug_format(notes_dir):
    make_note(notes_dir, folder="x", slug="Com Espaço")
    with pytest.raises(NoteError, match="slug"):
        load_notes(notes_dir)


def test_file_without_front_matter(notes_dir):
    folder = notes_dir / "2026" / "12" / "solta"
    folder.mkdir(parents=True)
    (folder / "index.md").write_text("Só texto, sem cabeçalho.\n", encoding="utf-8")
    with pytest.raises(NoteError, match="solta"):
        load_notes(notes_dir)


def test_work_is_read(notes_dir):
    make_note(notes_dir, files=("capa.jpg",), works=[{
        "kind": "book", "reference": "SANTOS, Carlos. *Nem tudo era italiano*. 2017.",
        "url": "https://exemplo.test/livro", "cover": "capa.jpg"}])
    work = load_notes(notes_dir)[0].works[0]
    assert work.kind == "book"
    assert work.url == "https://exemplo.test/livro"
    assert work.cover.name == "capa.jpg" and work.cover.exists()
    assert work.link_label == "comprar o livro"
    assert work.link_unavailable is False


def test_article_link_label(notes_dir):
    make_note(notes_dir, works=[{"kind": "article", "reference": "X", "url": "https://exemplo.test/a"}])
    assert load_notes(notes_dir)[0].works[0].link_label == "ler o texto"


def test_work_requires_url_or_flag(notes_dir):
    make_note(notes_dir, works=[{"kind": "book", "reference": "X"}])
    with pytest.raises(NoteError, match="url"):
        load_notes(notes_dir)


def test_work_without_url_passes_with_flag(notes_dir):
    make_note(notes_dir, works=[{"kind": "book", "reference": "X", "link_unavailable": True}])
    work = load_notes(notes_dir)[0].works[0]
    assert work.url is None and work.link_unavailable is True


def test_work_kind_must_be_known(notes_dir):
    make_note(notes_dir, works=[{"kind": "film", "reference": "X", "url": "https://exemplo.test"}])
    with pytest.raises(NoteError, match="kind"):
        load_notes(notes_dir)


def test_work_requires_reference(notes_dir):
    make_note(notes_dir, works=[{"kind": "book", "url": "https://exemplo.test"}])
    with pytest.raises(NoteError, match="reference"):
        load_notes(notes_dir)


def test_work_cover_must_exist(notes_dir):
    make_note(notes_dir, works=[{"kind": "book", "reference": "X", "url": "https://exemplo.test",
                                 "cover": "capa.jpg"}])
    with pytest.raises(NoteError, match="capa.jpg"):
        load_notes(notes_dir)


def test_several_works(notes_dir):
    make_note(notes_dir, works=[
        {"kind": "article", "reference": "A", "url": "https://exemplo.test/a"},
        {"kind": "article", "reference": "B", "url": "https://exemplo.test/b"}])
    assert [w.reference for w in load_notes(notes_dir)[0].works] == ["A", "B"]


def test_empty_notes_dir(notes_dir):
    assert load_notes(notes_dir) == []
