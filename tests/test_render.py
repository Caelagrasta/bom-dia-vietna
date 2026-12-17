import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest

from bdv.notes import load_notes
from bdv.render import BuildError, build_site, opening
from conftest import make_note

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COLOPHON = "Notas pensadas, escritas e fotografadas por Caetano Lagrasta. Estrutura do site: Claude (Anthropic)."
NOTE_1 = "2026/12/01/nem-tudo-era-italiano/index.html"
NOTE_2 = "2026/12/02/a-social-democracia/index.html"
NOTE_0 = "2026/11/30/nota-antiga/index.html"


def read(path):
    return Path(path).read_text(encoding="utf-8")


class Tags(HTMLParser):
    """Collects (tag, attributes) so tests compare decoded attribute values."""

    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def all(self, tag):
        return [attrs for name, attrs in self.tags if name == tag]

    def meta(self, key):
        for attrs in self.all("meta"):
            if attrs.get("property") == key or attrs.get("name") == key:
                return attrs.get("content")
        return None


def make_root(tmp_path, about=None, blog=None):
    root = tmp_path / "root"
    root.mkdir()
    shutil.copy(PROJECT_ROOT / "site.toml", root / "site.toml")
    for name in ("templates", "static", "content"):
        shutil.copytree(PROJECT_ROOT / name, root / name)
    (root / "notes").mkdir()
    # tests never depend on the real about text: pending unless a test supplies one
    (root / "content" / "sobre.md").write_text(about if about is not None else "PENDENTE\n", encoding="utf-8")
    (root / "content" / "sobre-este-blog.md").write_text(blog if blog is not None else "PENDENTE\n", encoding="utf-8")
    return root


def three_notes(root):
    notes = root / "notes"
    make_note(notes, date="2026-11-30", slug="nota-antiga", title="Nota antiga",
              body="Texto da nota antiga.", excerpt="Texto da nota antiga.",
              works=[{"kind": "article", "reference": "AUTOR. Artigo um.", "url": "https://exemplo.test/artigo"},
                     {"kind": "book", "reference": "AUTOR. Livro esgotado.", "link_unavailable": True}])
    make_note(notes, date="2026-12-01", slug="nem-tudo-era-italiano", title="Nem tudo era italiano",
              body="Lendo o livro *nem tudo era italiano*, percebe-se a coincidência.\n\nFim da nota um.",
              excerpt="Fim da nota um.", files=("capa.jpg",),
              works=[{"kind": "book", "reference": "SANTOS, Carlos. *Nem tudo era italiano*. 2017.",
                      "url": "https://exemplo.test/livro", "cover": "capa.jpg"}])
    make_note(notes, date="2026-12-02", slug="a-social-democracia", title="A social-democracia",
              body="Prosseguindo na leitura do ensaio.\n\nÚltima frase da nota dois.",
              excerpt="Última frase da nota dois.")


@pytest.fixture
def site(tmp_path):
    root = make_root(tmp_path)
    three_notes(root)
    out = tmp_path / "out"
    build_site(root, out)
    return root, out


def test_home_shows_latest_note_whole(site):
    _, out = site
    html = read(out / "index.html")
    assert "BOM DIA, VIETNÃ" in html and "notas de Caetano Lagrasta" in html
    assert "2/XII/2026" in html and "A social-democracia" in html
    assert "Última frase da nota dois." in html
    assert "Provocações reflexivas anteriores" in html and 'href="/notas/"' in html


def test_home_lists_previous_notes_newest_first(site):
    _, out = site
    html = read(out / "index.html")
    assert 'href="/2026/12/01/nem-tudo-era-italiano/"' in html and "1/XII/2026" in html
    assert html.index("Nem tudo era italiano") < html.index("Nota antiga")
    assert "Fim da nota um." not in html


def test_late_note_does_not_take_home(tmp_path):
    root = make_root(tmp_path)
    three_notes(root)
    make_note(root / "notes", date="2026-11-29", slug="atrasada", title="Nota atrasada",
              body="Texto atrasado.", excerpt="Texto atrasado.")
    out = tmp_path / "out"
    build_site(root, out)
    html = read(out / "index.html")
    assert "Última frase da nota dois." in html and "Texto atrasado." not in html
    assert (out / "2026/11/29/atrasada/index.html").exists()


def test_colophon_on_every_page(site):
    _, out = site
    pages = list(out.rglob("*.html"))
    assert len(pages) >= 5
    for page in pages:
        assert COLOPHON in read(page)


def test_work_schedule_notice_on_every_page(site):
    _, out = site
    notice = ("Este programa trabalha na escala 5x2 e está sujeito a "
              "variações de temperatura e pressão.")
    for page in out.rglob("*.html"):
        assert notice in read(page), page


def test_symbol_on_every_page(site):
    _, out = site
    for page in out.rglob("*.html"):
        tags = Tags(read(page))
        assert any(a.get("src") == "/static/symbol-small.svg" for a in tags.all("img")), page
        assert any(a.get("rel") == "icon" and a.get("href") == "/static/symbol-small.svg"
                   for a in tags.all("link")), page


def test_small_symbol_is_the_approved_drawing_with_heavier_strokes():
    import re
    approved = read(PROJECT_ROOT / "static/symbol.svg")
    small = read(PROJECT_ROOT / "static/symbol-small.svg")
    shapes = re.compile(r'<path d="[^"]*"/>')
    assert shapes.findall(small) == shapes.findall(approved)   # same strokes, same order, same geometry
    assert len(shapes.findall(approved)) > 10
    assert "stroke-width" in small and "stroke-width" not in approved


def test_static_files_are_copied(site):
    _, out = site
    assert (out / "static/style.css").is_file()
    assert (out / "static/symbol.svg").is_file()
    assert (out / "static/fonts/SpecialElite-Regular.ttf").is_file()
    assert (out / "static/fonts/CourierPrime-Regular.ttf").is_file()


def test_note_page_structure(site):
    _, out = site
    html = read(out / NOTE_1)
    order = [html.index("1/XII/2026"), html.index("Nem tudo era italiano</h1>"),
             html.index("Fim da nota um."), html.index("OBRA LIDA")]
    assert "Caetano Lagrasta</p>" not in html and 'class="signature"' not in html   # the header already names the author
    assert order == sorted(order)
    assert "<em>nem tudo era italiano</em>" in html
    assert "comprar o livro" in html and 'href="https://exemplo.test/livro"' in html


def test_note_head(site):
    _, out = site
    tags = Tags(read(out / NOTE_1))
    assert "<title>Nem tudo era italiano — Bom dia, Vietnã</title>" in read(out / NOTE_1)
    assert tags.meta("og:title") == "Nem tudo era italiano"
    assert tags.meta("og:url") == "https://bomdiavietna.blog.br/2026/12/01/nem-tudo-era-italiano/"
    assert tags.meta("og:image").startswith("https://bomdiavietna.blog.br/2026/12/01/nem-tudo-era-italiano/og.png?v=")
    assert tags.meta("og:type") == "article"
    assert tags.meta("og:description") == "Lendo o livro nem tudo era italiano, percebe-se a coincidência."
    assert tags.meta("twitter:card") == "summary_large_image"
    assert any(a.get("type") == "application/rss+xml" and a.get("href") == "/feed.xml" for a in tags.all("link"))


def test_cover_is_copied_and_shown(site):
    _, out = site
    assert (out / "2026/12/01/nem-tudo-era-italiano/capa.jpg").is_file()
    tags = Tags(read(out / NOTE_1))
    assert any(a.get("src") == "/2026/12/01/nem-tudo-era-italiano/capa.jpg" for a in tags.all("img"))


def test_prev_next(site):
    _, out = site
    first, middle, last = read(out / NOTE_0), read(out / NOTE_1), read(out / NOTE_2)
    assert "nota anterior" not in first and "nota seguinte" in first
    assert "nota anterior" in middle and "nota seguinte" in middle
    assert 'href="/2026/11/30/nota-antiga/"' in middle and 'href="/2026/12/02/a-social-democracia/"' in middle
    assert "nota anterior" in last and "nota seguinte" not in last
    assert "todas as notas" in middle


def test_all_notes_grouped_by_month(site):
    _, out = site
    html = read(out / "notas/index.html")
    assert html.index("XII/2026</h2>") < html.index("XI/2026</h2>")
    assert html.index("2/XII/2026") < html.index("1/XII/2026") < html.index("30/XI/2026")
    assert 'href="/2026/12/02/a-social-democracia/"' in html


def test_note_without_works(site):
    _, out = site
    assert "OBRA LIDA" not in read(out / NOTE_2)


def test_two_works_one_without_cover_or_link(site):
    _, out = site
    html = read(out / NOTE_0)
    assert html.count("OBRA LIDA") == 2
    assert "Livro esgotado." in html
    work_links = [a for a in Tags(html).all("a") if a.get("href", "").startswith("http")]
    assert [a["href"] for a in work_links] == ["https://exemplo.test/artigo"]
    assert "ler o texto" in html and "comprar o livro" not in html


def test_special_characters_survive(tmp_path):
    root = make_root(tmp_path)
    make_note(root / "notes", slug="aspas", title='Aspas "duplas" & <tags>',
              body='¿como "sair da toca"? Depois, R&D < tudo.', excerpt='¿como "sair da toca"?')
    out = tmp_path / "out"
    build_site(root, out)
    html = read(out / "2026/12/01/aspas/index.html")
    tags = Tags(html)
    assert tags.meta("og:title") == 'Aspas "duplas" & <tags>'
    assert tags.meta("og:description") == '¿como "sair da toca"?'
    assert "<tags>" not in html
    assert "¿como" in html and "R&amp;D &lt; tudo." in html


def test_no_scripts_no_external_resources(site):
    _, out = site
    for page in out.rglob("*.html"):
        html = read(page)
        tags = Tags(html)
        assert "<script" not in html.lower()
        for tag in ("img", "source", "iframe", "video", "audio"):
            for attrs in tags.all(tag):
                assert attrs.get("src", "/").startswith("/"), (page, attrs)
        for attrs in tags.all("link"):
            if attrs.get("rel") == "canonical":   # the page's own address, not a loaded resource
                assert attrs["href"].startswith("https://bomdiavietna.blog.br/"), (page, attrs)
            else:
                assert attrs["href"].startswith("/"), (page, attrs)
        for attrs in tags.all("a"):
            href = attrs.get("href", "/")
            assert href.startswith("/") or href.startswith("https://exemplo.test/"), (page, href)


def test_css_loads_nothing_from_outside(site):
    _, out = site
    css = read(out / "static/style.css")
    assert "http" not in css and "@import" not in css
    assert "#efeee9" in css and "#222222" in css and "#8a2b22" in css


def test_paragraphs_are_justified(site):
    _, out = site
    css = read(out / "static/style.css")
    rule = css[css.index(".note-body p {"):]
    rule = rule[:rule.index("}")]
    assert "text-align: justify" in rule
    assert "hyphens: auto" in rule   # keeps the gaps between words small on narrow screens
    assert '<html lang="pt-BR">' in read(out / "index.html")   # hyphenation needs the language


def test_about_hidden_while_pending(site):
    _, out = site
    assert not (out / "sobre").exists()
    assert 'href="/sobre/"' not in read(out / "index.html")


def test_about_shown_when_written(tmp_path):
    root = make_root(tmp_path, about="Caetano escreve notas em cadernos desde *1964*.\n")
    three_notes(root)
    out = tmp_path / "out"
    build_site(root, out)
    about = read(out / "sobre/index.html")
    assert "cadernos desde <em>1964</em>" in about and COLOPHON in about
    assert 'href="/sobre/"' in read(out / "index.html")


def test_about_page_with_sections_and_contact(tmp_path):
    about = ("## Sobre o autor\n\nUm parágrafo.\n\n## Sobre este blog\n\nOutro parágrafo.\n\n"
             "Contato: [autor@exemplo.test](mailto:autor@exemplo.test)\n")
    root = make_root(tmp_path, about=about)
    out = tmp_path / "out"
    build_site(root, out)
    html = read(out / "sobre/index.html")
    assert "<h2>Sobre o autor</h2>" in html and "<h2>Sobre este blog</h2>" in html
    assert 'href="mailto:autor@exemplo.test"' in html
    assert "<title>Sobre o autor — Bom dia, Vietnã</title>" in html
    assert ".note-body h2 {" in read(out / "static/style.css")


def test_the_real_about_page_builds_or_is_pending():
    text = read(PROJECT_ROOT / "content" / "sobre.md")
    assert "PENDENTE" in text or "## Sobre o autor" in text


def test_refuses_nonempty_out_dir(tmp_path):
    root = make_root(tmp_path)
    three_notes(root)
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("precious", encoding="utf-8")
    with pytest.raises(BuildError):
        build_site(root, out)
    assert [p.name for p in out.iterdir()] == ["keep.txt"]
    assert read(out / "keep.txt") == "precious"


def test_accepts_existing_empty_out_dir(tmp_path):
    root = make_root(tmp_path)
    three_notes(root)
    out = tmp_path / "out"
    out.mkdir()
    build_site(root, out)
    assert (out / "index.html").is_file()


def test_site_without_notes_still_builds(tmp_path):
    root = make_root(tmp_path)
    out = tmp_path / "out"
    build_site(root, out)
    assert COLOPHON in read(out / "index.html")


def _note_with_body(tmp_path, body):
    notes = tmp_path / "n"
    notes.mkdir()
    make_note(notes, body=body, excerpt=body.split()[0])
    return load_notes(notes)[0]


def test_opening_is_the_first_sentence(tmp_path):
    assert opening(_note_with_body(tmp_path, "Frase curta. Segunda frase.")) == "Frase curta."


def test_opening_does_not_stop_at_page_abbreviations(tmp_path):
    note = _note_with_body(tmp_path, "Como se lê às pp. 50-51 do ensaio. Outra frase.")
    assert opening(note) == "Como se lê às pp. 50-51 do ensaio."


def test_opening_stays_inside_the_first_paragraph(tmp_path):
    note = _note_with_body(tmp_path, "Parágrafo sem ponto final\n\nSegundo parágrafo.")
    assert opening(note) == "Parágrafo sem ponto final"


def test_opening_marks_the_cut_of_a_long_sentence(tmp_path):
    text = opening(_note_with_body(tmp_path, "palavra " * 100), limit=300)
    assert text.endswith(" [...]") and len(text) <= 306
    assert set(text[:-6].split(" ")) == {"palavra"}


def test_opening_keeps_a_sentence_that_ends_just_past_the_limit(tmp_path):
    sentence = ("palavra " * 38).strip() + ", e o presente."          # 318 characters
    assert 300 < len(sentence) <= 360
    assert opening(_note_with_body(tmp_path, sentence + " Outra frase."), limit=300) == sentence


def test_opening_cuts_a_very_long_sentence_at_a_pause_not_mid_clause(tmp_path):
    body = ("palavra " * 34).strip() + ", segunda parte da frase, " + ("resto " * 40).strip() + "."
    text = opening(_note_with_body(tmp_path, body), limit=300)
    assert text.endswith("segunda parte da frase [...]")
    assert body.startswith(text[:-6])


def test_footer_link_names_the_about_page(tmp_path):
    root = make_root(tmp_path, about="## Sobre o autor\n\nUm parágrafo.\n")
    out = tmp_path / "out"
    build_site(root, out)
    assert '<a href="/sobre/">sobre o autor</a>' in read(out / "index.html")


AUTHOR_LINK = '<a href="/sobre/">sobre o autor</a>'
BLOG_LINK = '<a href="/sobre-este-blog/">sobre este blog</a>'


def test_blog_page_and_footer_links(tmp_path):
    root = make_root(tmp_path, about="## Sobre o autor\n\nUm parágrafo.\n", blog="## Sobre este blog\n")
    three_notes(root)
    out = tmp_path / "out"
    build_site(root, out)
    blog = read(out / "sobre-este-blog/index.html")
    assert "<h2>Sobre este blog</h2>" in blog and "<title>Sobre este blog — Bom dia, Vietnã</title>" in blog
    assert AUTHOR_LINK in blog and BLOG_LINK not in blog          # a page does not link to itself
    author = read(out / "sobre/index.html")
    assert BLOG_LINK in author and AUTHOR_LINK not in author
    for page in ("index.html", "notas/index.html", "2026/12/01/nem-tudo-era-italiano/index.html"):
        html = read(out / page)
        assert AUTHOR_LINK in html and BLOG_LINK in html


def test_blog_page_hidden_while_pending(tmp_path):
    root = make_root(tmp_path, about="## Sobre o autor\n\nUm parágrafo.\n")
    out = tmp_path / "out"
    build_site(root, out)
    assert not (out / "sobre-este-blog").exists()
    assert "sobre este blog" not in read(out / "index.html")


def test_header_phrase_opens_the_index_of_notes(site):
    _, out = site
    for page in ("index.html", "2026/12/01/nem-tudo-era-italiano/index.html"):
        assert '<a class="mast-tagline" href="/notas/">notas de Caetano Lagrasta</a>' in read(out / page)
    index = read(out / "notas/index.html")
    assert ">Nem tudo era italiano</a>" in index


def test_every_page_shares_with_an_image(site):
    _, out = site
    latest = '<meta property="og:image" content="https://bomdiavietna.blog.br/2026/12/02/a-social-democracia/og.png?v='
    for page in ("index.html", "notas/index.html"):
        html = read(out / page)
        assert latest in html and '<meta name="twitter:card" content="summary_large_image">' in html
    home = read(out / "index.html")
    assert '<meta property="og:title" content="A social-democracia — Bom dia, Vietnã">' in home
    own = read(out / "2026/12/01/nem-tudo-era-italiano/index.html")
    assert own.count('property="og:image"') == 1 and "2026/12/01/nem-tudo-era-italiano/og.png" in own


def test_site_without_notes_has_no_share_image(tmp_path):
    root = make_root(tmp_path)
    out = tmp_path / "out"
    build_site(root, out)
    assert 'property="og:image"' not in read(out / "index.html")


def test_share_image_address_changes_when_the_drawing_changes(tmp_path):
    """Chat apps keep an image by its address: a new drawing needs a new address, the same drawing keeps it."""
    import re
    addresses = []
    for name, title in (("a", None), ("b", None), ("c", "Outro nome")):
        (tmp_path / name).mkdir()
        root = make_root(tmp_path / name)
        three_notes(root)
        if title:
            toml = root / "site.toml"
            toml.write_text(toml.read_text(encoding="utf-8").replace('title = "Bom dia, Vietnã"', f'title = "{title}"'),
                            encoding="utf-8")
        out = tmp_path / name / "out"
        build_site(root, out)
        addresses.append(re.search(r'og\.png\?v=([0-9a-f]{8})"', read(out / NOTE_2)).group(1))
        assert (out / "2026/12/02/a-social-democracia/og.png").is_file()
    assert addresses[0] == addresses[1] != addresses[2]


@pytest.mark.parametrize("body, expected", [
    ("Lendo o livro do Prof. Carlos José, percebe-se algo. Segunda frase.", "Lendo o livro do Prof. Carlos José, percebe-se algo."),
    ("Li ontem J. K. Galbraith de novo. Outra frase.", "Li ontem J. K. Galbraith de novo."),
    ("Em S. Paulo chove. E muito.", "Em S. Paulo chove."),
    ("O art. 5º da C. F. diz isso. Depois, nada.", "O art. 5º da C. F. diz isso."),
    ("Falou a Dra. Ana e o Sr. Pedro. Fim.", "Falou a Dra. Ana e o Sr. Pedro."),
    ("Chegou tarde. Saiu cedo.", "Chegou tarde."),
])
def test_opening_does_not_stop_at_abbreviations_or_initials(tmp_path, body, expected):
    assert opening(_note_with_body(tmp_path, body)) == expected


def _build_with_buttondown(tmp_path, username):
    root = make_root(tmp_path)
    three_notes(root)
    lines = [line for line in read(root / "site.toml").splitlines() if not line.startswith("buttondown")]
    if username is not None:
        lines.append(f'buttondown = "{username}"')
    (root / "site.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    build_site(root, tmp_path / "out")
    return tmp_path / "out"


def test_subscribe_form_on_home_and_notes(tmp_path):
    out = _build_with_buttondown(tmp_path, "conta")
    for page in ("index.html", NOTE_0, NOTE_1, NOTE_2):
        tags = Tags(read(out / page))
        [form] = tags.all("form")
        assert form["action"] == "https://buttondown.com/api/emails/embed-subscribe/conta"
        assert form["method"] == "post"
        [email] = [a for a in tags.all("input") if a.get("name") == "email"]
        assert email["type"] == "email" and "required" in email
        assert any(a.get("for") == email["id"] for a in tags.all("label"))
    assert "<form" not in read(out / "notas/index.html")


@pytest.mark.parametrize("username", [None, ""])
def test_no_subscribe_form_without_account(tmp_path, username):
    out = _build_with_buttondown(tmp_path, username)
    assert all("<form" not in read(page) for page in out.rglob("*.html"))


def test_note_photos_are_copied_and_the_dedication_is_not_the_opening(tmp_path):
    root = make_root(tmp_path)
    body = ('<p class="dedication">Ao amigo</p>\n\nPrimeira frase. Segunda.\n\n'
            '<div class="photos">\n<img src="/2026/12/08/com-foto/mar.jpg" alt="Mar">\n</div>')
    make_note(root / "notes", date="2026-12-08", slug="com-foto", body=body, excerpt="Primeira frase.",
              files=("mar.jpg",))
    out = tmp_path / "out"
    build_site(root, out)
    assert (out / "2026/12/08/com-foto/mar.jpg").read_bytes() == b"fake image"
    page = read(out / "2026/12/08/com-foto/index.html")
    assert Tags(page).meta("og:description") == "Primeira frase."
    assert 'class="dedication"' in page
    feed = read(out / "feed.xml")
    assert "https://bomdiavietna.blog.br/2026/12/08/com-foto/mar.jpg" in feed
    assert 'src="/2026' not in feed


def test_link_previews_are_numbered_in_order_of_the_notes(tmp_path):
    root = make_root(tmp_path)
    make_note(root / "notes", date="2026-12-07", slug="primeira")
    make_note(root / "notes", date="2026-12-08", slug="segunda")
    out = tmp_path / "out"
    build_site(root, out)
    first = (out / "2026/12/07/primeira/og.png").read_bytes()
    second = (out / "2026/12/08/segunda/og.png").read_bytes()
    assert first != second


def test_short_title_drops_the_series_prefix():
    from bdv.render import short_title
    assert short_title("Provocação reflexiva nº 1 - Cultura") == "Cultura"
    assert short_title("Provocação reflexiva nº 12 – Ócio") == "Ócio"
    assert short_title("No meu tempo…") == "No meu tempo…"


def test_earlier_list_shows_only_the_short_title(tmp_path):
    root = make_root(tmp_path)
    three_notes(root)
    make_note(root / "notes", date="2026-11-29", slug="cultura", title="Provocação reflexiva nº 1 - Cultura",
              body="Texto da cultura.", excerpt="Texto da cultura.")
    out = tmp_path / "out"
    build_site(root, out)
    html = read(out / "index.html")
    assert '<a href="/2026/11/29/cultura/">Cultura</a>' in html
    assert "Provocação reflexiva nº 1" not in html.split('class="earlier"')[1]
    assert "Provocação reflexiva nº 1 - Cultura" in read(out / "2026/11/29/cultura/index.html")


def test_links_to_other_sites_open_in_a_new_tab(tmp_path):
    root = make_root(tmp_path, about="Veja [fora](https://exemplo.org/sobre).")
    make_note(root / "notes", body="Uma [fonte](https://exemplo.org/a?b=1&c=2) e uma [nota](/notas/).", excerpt="Uma fonte",
              works=[{"kind": "article", "reference": "*Obra*", "url": "https://exemplo.org/obra"}])
    build_site(root, tmp_path / "out")
    for page in ("index.html", "2026/12/01/nota-de-teste/index.html", "sobre/index.html"):
        links = [a for a in Tags(read(tmp_path / "out" / page)).all("a") if a.get("href")]
        outside = [a for a in links if a["href"].startswith("https://exemplo.org/")]
        assert outside
        assert all(a.get("target") == "_blank" and a.get("rel") == "noopener" for a in outside)
        assert all("target" not in a for a in links if a["href"].startswith("/"))
