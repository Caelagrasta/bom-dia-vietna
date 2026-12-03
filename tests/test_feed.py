import xml.etree.ElementTree as ET

import pytest

from bdv.config import load_config
from bdv.feed import write_feed
from bdv.notes import load_notes
from bdv.render import build_site
from conftest import make_note
from test_render import make_root, site, three_notes  # noqa: F401  (site is a fixture)

CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"


def items_of(out):
    return ET.parse(out / "feed.xml").getroot().findall("./channel/item")


def test_feed_is_valid_xml_with_latest_first(site):
    _, out = site
    root = ET.parse(out / "feed.xml").getroot()
    assert root.tag == "rss" and root.get("version") == "2.0"
    assert root.findtext("./channel/title") == "Bom dia, Vietnã"
    assert root.findtext("./channel/link") == "https://bomdiavietna.blog.br/"
    assert root.findtext("./channel/description") == "notas de Caetano Lagrasta Neto"
    assert root.findtext("./channel/language") == "pt-BR"
    links = [item.findtext("link") for item in root.findall("./channel/item")]
    assert links == ["https://bomdiavietna.blog.br/2026/12/02/a-social-democracia/",
                     "https://bomdiavietna.blog.br/2026/12/01/nem-tudo-era-italiano/",
                     "https://bomdiavietna.blog.br/2026/11/30/nota-antiga/"]


def test_item_carries_address_date_and_opening(site):
    _, out = site
    item = items_of(out)[1]
    assert item.findtext("title") == "Nem tudo era italiano"
    assert item.findtext("guid") == item.findtext("link")
    assert item.findtext("pubDate") == "Tue, 01 Dec 2026 12:00:00 -0300"
    assert item.findtext("description") == "Lendo o livro nem tudo era italiano, percebe-se a coincidência."


def test_item_carries_the_whole_note_and_the_work_link(site):
    _, out = site
    body = items_of(out)[1].findtext(CONTENT)
    assert "<em>nem tudo era italiano</em>" in body and "Fim da nota um." in body
    assert body.index("Fim da nota um.") < body.index("OBRA LIDA")
    assert "Caetano Lagrasta" not in body.replace("Caetano Lagrasta Neto", "")
    assert 'href="https://exemplo.test/livro"' in body and "comprar o livro" in body
    assert "OBRA LIDA" not in items_of(out)[0].findtext(CONTENT)


def test_feed_escapes_special_chars(tmp_path):
    root = make_root(tmp_path)
    make_note(root / "notes", slug="aspas", title='Aspas "duplas" & <tags>',
              body='¿como "sair da toca"? Depois, R&D < tudo.', excerpt='¿como "sair da toca"?')
    out = tmp_path / "out"
    build_site(root, out)
    item = items_of(out)[0]
    assert item.findtext("title") == 'Aspas "duplas" & <tags>'
    assert "R&amp;D &lt; tudo." in item.findtext(CONTENT)


def test_feed_caps_at_20(tmp_path):
    root = make_root(tmp_path)
    for day in range(1, 26):
        make_note(root / "notes", date=f"2026-10-{day:02d}", slug=f"nota-{day}", title=f"Nota {day}")
    out = tmp_path / "out"
    build_site(root, out)
    titles = [item.findtext("title") for item in items_of(out)]
    assert len(titles) == 20
    assert titles[0] == "Nota 25" and titles[-1] == "Nota 6"


def test_feed_without_notes_is_still_valid(tmp_path):
    root = make_root(tmp_path)
    out = tmp_path / "out"
    build_site(root, out)
    assert items_of(out) == []


def test_feed_is_never_overwritten(tmp_path):
    root = make_root(tmp_path)
    three_notes(root)
    out = tmp_path / "out"
    out.mkdir()
    (out / "feed.xml").write_text("precious", encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_feed(load_notes(root / "notes"), load_config(root), out)
    assert (out / "feed.xml").read_text(encoding="utf-8") == "precious"
