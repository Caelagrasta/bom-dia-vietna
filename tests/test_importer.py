from datetime import date

import docx
import markdown
import pytest

from bdv.importer import create_note, docx_to_markdown, escape_markdown, find_doubts, slugify
from bdv.notes import NoteError, load_notes, to_plain_text

BODY = "Lendo o livro *nem tudo era italiano*, de Casé.\n\nSegundo parágrafo, com fim."


def make_docx(tmp_path, paragraphs, name="nota.docx"):
    """paragraphs: list of paragraphs, each a list of (text, italic) runs."""
    document = docx.Document()
    for runs in paragraphs:
        paragraph = document.add_paragraph()
        for text, italic in runs:
            paragraph.add_run(text).italic = italic
    path = tmp_path / name
    document.save(path)
    return path


def test_docx_preserves_text_and_italics(tmp_path):
    path = make_docx(tmp_path, [[("Lendo o livro ", False), ("nem tudo era italiano", True), (", de Casé.", False)]])
    assert docx_to_markdown(path) == "Lendo o livro *nem tudo era italiano*, de Casé."


def test_docx_paragraphs_are_separated_and_empty_ones_dropped(tmp_path):
    path = make_docx(tmp_path, [[("Primeiro.", False)], [("", False)], [("   ", False)], [("Segundo.", None)]])
    assert docx_to_markdown(path) == "Primeiro.\n\nSegundo."


def test_docx_italic_split_in_several_runs_becomes_one_passage(tmp_path):
    path = make_docx(tmp_path, [[("o livro ", False), ("nem tudo ", True), ("era italiano", True), (" segue", False)]])
    assert docx_to_markdown(path) == "o livro *nem tudo era italiano* segue"


def test_docx_spaces_at_the_edge_of_italics_stay_outside_the_marks(tmp_path):
    path = make_docx(tmp_path, [[("o livro", False), (" nem tudo ", True), ("segue", False)]])
    text = docx_to_markdown(path)
    assert text == "o livro *nem tudo* segue"
    assert "<em>nem tudo</em>" in markdown.markdown(text)


def test_docx_text_that_looks_like_markdown_is_shown_as_typed(tmp_path):
    typed = ["1. Primeiro ponto, 2 * 3 = 6 e a_b_c", "# não é título", "x < y e R&D; veja [nota](1)"]
    path = make_docx(tmp_path, [[(line, False)] for line in typed])
    text = docx_to_markdown(path)
    assert [to_plain_text(block) for block in text.split("\n\n")] == typed


def test_docx_keeps_typing_slips_untouched(tmp_path):
    typed = "Fim  aqui , e e pronto (DOI-CODI, torturas."
    assert to_plain_text(docx_to_markdown(make_docx(tmp_path, [[(typed, False)]]))) == "Fim aqui , e e pronto (DOI-CODI, torturas."
    assert "Fim  aqui , e e pronto (DOI-CODI, torturas." == docx_to_markdown(make_docx(tmp_path, [[(typed, False)]], "b.docx"))


@pytest.mark.parametrize("raw", [
    "1. Primeiro ponto", "# não é título", "a * b _ c", "- não é lista", "+ também não", "x < y", "> não é citação",
    "um <b>negrito</b> digitado", "crase ` solta e `duas`", "barra \\ invertida \\* aqui", "veja [isto](http://exemplo.test)",
    "[ref]: http://exemplo.test", "*asteriscos* e _sublinhas_ e **dois**", "1964. Ano do golpe", "R&D e &amp; e &#233;",
    "---", "![imagem](x.png)", "a <http://exemplo.test> b",
])
def test_markdown_significant_text_survives_roundtrip(raw):
    html = markdown.markdown(escape_markdown(raw))
    assert to_plain_text(escape_markdown(raw)) == raw
    assert not any(tag in html for tag in ("<ol", "<ul", "<h1", "<em", "<strong", "<blockquote", "<code", "<a ", "<b>", "<hr", "<img"))


def test_find_doubts_reports_real_cases():
    doubts = find_doubts("chega aos 60 e à ditadura Civil (DOI-CODI, torturas. Fim  aqui , e e pronto.")
    assert any("(" in d and "sem par" in d for d in doubts)
    assert any("repetida" in d and "e e" in d for d in doubts)
    assert any("espaço antes" in d for d in doubts)
    assert any("dois espaços" in d for d in doubts)
    assert len(doubts) == 4


def test_find_doubts_quotes_and_brackets():
    assert len(find_doubts('Ele disse "olho da rua e saiu.')) == 1
    assert len(find_doubts("Fecha sem abrir) e segue.")) == 1
    assert len(find_doubts("Abre [colchete e segue.")) == 1
    assert len(find_doubts("Abre “aspas curvas e segue.")) == 1


def test_find_doubts_gives_surrounding_text():
    text = "a" * 100 + " (aberto " + "b" * 100
    [doubt] = find_doubts(text)
    assert "a" * 39 + " (aberto " + "b" * 33 in doubt     # 40 characters on each side of the mark
    assert "a" * 40 not in doubt and "b" * 34 not in doubt


def test_find_doubts_clean_text():
    assert find_doubts('Texto limpo, com "aspas" (e parênteses).') == []
    assert find_doubts("Às portas das escolas... E segue [...] assim; por que não? às crianças.") == []
    assert find_doubts("Um parágrafo (aberto.\n\nOutro fechado) aqui.") != []   # pairs do not cross paragraphs


def test_slugify():
    assert slugify("Nem tudo era italiano") == "nem-tudo-era-italiano"
    assert slugify("A social-democracia") == "a-social-democracia"
    assert slugify("¿O que fazer? — Lênin") == "o-que-fazer-lenin"
    assert slugify("  Ação & reação, 1964  ") == "acao-reacao-1964"


def new_note(root, **overrides):
    args = dict(note_date=date(2026, 12, 1), order=1, title="Nem tudo era italiano", slug="nem-tudo-era-italiano",
                body_md=BODY, excerpt="Segundo parágrafo, com fim.", works=[], cover_files=[])
    args.update(overrides)
    return create_note(root, **args)


def test_create_note_roundtrips(tmp_path):
    cover = tmp_path / "foto da capa.jpeg"
    cover.write_bytes(b"image bytes")
    works = [{"kind": "book", "reference": "SANTOS, Carlos. *Nem tudo era italiano*. 2017.",
              "url": "https://exemplo.test/livro", "cover": "foto da capa.jpeg"}]
    folder = new_note(tmp_path, works=works, cover_files=[cover], title='Título: com "aspas" e dois-pontos')
    assert folder == tmp_path / "notes" / "2026" / "12" / "2026-12-01-nem-tudo-era-italiano"
    [note] = load_notes(tmp_path / "notes")
    assert (note.date, note.order, note.slug) == (date(2026, 12, 1), 1, "nem-tudo-era-italiano")
    assert note.title == 'Título: com "aspas" e dois-pontos'
    assert note.excerpt == "Segundo parágrafo, com fim."
    assert note.body_md.strip() == BODY
    assert note.works[0].url == "https://exemplo.test/livro"
    assert note.works[0].cover.read_bytes() == b"image bytes"
    assert cover.read_bytes() == b"image bytes"            # the original stays where it was


def test_create_note_refuses_existing(tmp_path):
    folder = new_note(tmp_path)
    before = (folder / "index.md").read_bytes()
    with pytest.raises(FileExistsError):
        new_note(tmp_path, body_md="Outro texto. Segundo parágrafo, com fim.")
    assert (folder / "index.md").read_bytes() == before
    assert [p.name for p in folder.iterdir()] == ["index.md"]


@pytest.mark.parametrize("overrides, word", [
    ({"excerpt": "frase que não está na nota"}, "excerpt"),
    ({"slug": "Com Maiúsculas"}, "slug"),
    ({"order": 0}, "order"),
    ({"works": [{"kind": "book", "reference": "Livro sem link."}]}, "url"),
    ({"works": [{"kind": "book", "reference": "Livro.", "url": "https://exemplo.test", "cover": "falta.jpg"}]}, "cover"),
])
def test_create_note_writes_nothing_when_the_note_is_invalid(tmp_path, overrides, word):
    with pytest.raises(NoteError, match=word):
        new_note(tmp_path, **overrides)
    assert not (tmp_path / "notes").exists() or list((tmp_path / "notes").rglob("*")) == []


def test_create_note_refuses_a_second_note_with_the_same_order_that_day(tmp_path):
    new_note(tmp_path)
    with pytest.raises(NoteError, match="order"):
        new_note(tmp_path, slug="outra-nota", title="Outra nota")
    assert len(list((tmp_path / "notes").rglob("index.md"))) == 1
    new_note(tmp_path, slug="outra-nota", title="Outra nota", order=2)
    assert [n.slug for n in load_notes(tmp_path / "notes")] == ["nem-tudo-era-italiano", "outra-nota"]


def test_create_note_refuses_two_covers_with_the_same_name(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    for sub in ("a", "b"):
        (tmp_path / sub / "capa.jpg").write_bytes(sub.encode())
    with pytest.raises(NoteError, match="capa.jpg"):
        new_note(tmp_path, cover_files=[tmp_path / "a" / "capa.jpg", tmp_path / "b" / "capa.jpg"])
    assert not (tmp_path / "notes").exists()


def test_docx_with_tracked_insertion_is_refused_instead_of_losing_words(tmp_path):
    from docx.oxml import OxmlElement
    document = docx.Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("Texto antes ")
    inserted, run, text = OxmlElement("w:ins"), OxmlElement("w:r"), OxmlElement("w:t")
    text.text = "palavra inserida "
    run.append(text)
    inserted.append(run)
    paragraph._p.append(inserted)
    paragraph.add_run("texto depois.")
    path = tmp_path / "controle.docx"
    document.save(str(path))
    with pytest.raises(NoteError, match="palavra inserida"):
        docx_to_markdown(path)


def test_docx_with_text_in_a_table_is_refused(tmp_path):
    document = docx.Document()
    document.add_paragraph("Um parágrafo.")
    document.add_table(rows=1, cols=1).cell(0, 0).text = "texto em tabela"
    path = tmp_path / "tabela.docx"
    document.save(str(path))
    with pytest.raises(NoteError, match="texto em tabela"):
        docx_to_markdown(path)
