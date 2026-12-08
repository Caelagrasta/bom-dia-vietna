from pathlib import Path

import pytest
from PIL import Image, ImageFont

from bdv.cards import CardError, instagram_card, marked_excerpt, og_card, site_card, symbol_image, wrap
from bdv.config import load_config
from bdv.notes import load_notes
from conftest import make_note
from test_render import site  # noqa: F401  (fixture)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FONTS = PROJECT_ROOT / "static" / "fonts"
PAPER, INK, DATE_RED = (0xEF, 0xEE, 0xE9), (0x22, 0x22, 0x22), (0x8A, 0x2B, 0x22)
CAP_GREEN, FLAG_RED = (0x2F, 0x4A, 0x32), (0xD4, 0x2A, 0x1F)
BODY = ("Lendo o livro, percebe-se a coincidência. Os negros vão percebendo que a formação também "
        "não é garantia de emprego e sobrevivência, assim como o voto não é poder, mas sempre será "
        "melhor do que nada. Fim da nota.")
EXCERPT = ("a formação também não é garantia de emprego e sobrevivência, assim como o voto não é "
           "poder, mas sempre será melhor do que nada.")


@pytest.fixture
def cfg():
    return load_config(PROJECT_ROOT)


def one_note(tmp_path, **kwargs):
    notes = tmp_path / "n"
    notes.mkdir(parents=True)
    kwargs.setdefault("body", BODY)
    kwargs.setdefault("excerpt", EXCERPT)
    make_note(notes, **kwargs)
    return load_notes(notes)[0]


def colors_of(image):
    return image.getcolors(maxcolors=image.width * image.height)


def count_near(image, color, box=None, tolerance=40):
    image = image.convert("RGB")
    if box:
        image = image.crop(box)
    return sum(n for n, p in colors_of(image) if all(abs(a - b) <= tolerance for a, b in zip(p, color)))


def test_sizes(tmp_path, cfg):
    note = one_note(tmp_path)
    assert instagram_card(note, cfg, FONTS).size == (1080, 1350)
    assert og_card(note, cfg, FONTS).size == (1200, 630)


def test_background_and_inks(tmp_path, cfg):
    card = instagram_card(one_note(tmp_path), cfg, FONTS)
    assert card.convert("RGB").getpixel((5, 5)) == PAPER
    assert count_near(card, INK, tolerance=10) > 2000        # text and rule
    assert count_near(card, DATE_RED, tolerance=10) > 100    # the date


def test_margins_stay_empty(tmp_path, cfg):
    for card in (instagram_card(one_note(tmp_path), cfg, FONTS), og_card(one_note(tmp_path / "b"), cfg, FONTS)):
        w, h = card.size
        rgb = card.convert("RGB")
        for box in ((0, 0, w, 90), (0, h - 90, w, h), (0, 0, 90, h), (w - 90, 0, w, h)):
            assert [p for _, p in colors_of(rgb.crop(box))] == [PAPER], box


def test_symbol_is_drawn_on_both_cards(tmp_path, cfg):
    note = one_note(tmp_path)
    card = instagram_card(note, cfg, FONTS)
    corner = (card.width // 2, 90, card.width - 90, 320)
    assert count_near(card, CAP_GREEN, corner) > 150
    assert count_near(card, FLAG_RED, corner) > 30
    middle = (300, 60, 900, 330)
    assert count_near(og_card(note, cfg, FONTS), CAP_GREEN, middle) > 150
    assert count_near(og_card(note, cfg, FONTS), FLAG_RED, middle) > 30


def test_link_preview_keeps_everything_in_the_middle_square(tmp_path, cfg):
    """Chat apps crop the wide image to a square: only the symbol and the site name, centred, nothing at the sides."""
    long_title = "Um título comprido de nota que não cabe numa linha só"
    for note in (one_note(tmp_path), one_note(tmp_path / "b", title=long_title)):
        card = og_card(note, cfg, FONTS).convert("RGB")
        for side in ((0, 0, 300, 630), (900, 0, 1200, 630)):
            assert [p for _, p in colors_of(card.crop(side))] == [PAPER], side
        assert count_near(card, DATE_RED, tolerance=10) == 0          # no date
        assert count_near(card, INK, (300, 330, 900, 630), tolerance=10) > 300   # the site name, under the symbol
        left = count_near(card, INK, (300, 0, 600, 630), tolerance=10)
        right = count_near(card, INK, (600, 0, 900, 630), tolerance=10)
        assert abs(left - right) < 0.35 * max(left, right)            # centred
    cards = [og_card(one_note(tmp_path / "c"), cfg, FONTS), og_card(one_note(tmp_path / "d", title="Outro título"), cfg, FONTS)]
    assert cards[0].tobytes() == cards[1].tobytes()                   # the same for every note


def test_symbol_image_comes_from_the_approved_drawing():
    symbol = symbol_image(PROJECT_ROOT / "static" / "symbol.svg", 600)
    assert symbol.mode == "RGBA" and symbol.width == 600
    assert 2.0 < symbol.width / symbol.height < 2.6           # the cap is about twice as wide as tall
    assert symbol.getpixel((0, 0))[3] == 0                    # transparent, no background
    opaque = [(n, p[:3]) for n, p in colors_of(symbol) if p[3] > 200]
    assert sum(n for n, p in opaque if p == CAP_GREEN) > 500
    assert sum(n for n, p in opaque if p == FLAG_RED) > 100


def test_wrap_never_exceeds_width_nor_drops_words():
    font = ImageFont.truetype(str(FONTS / "CourierPrime-Regular.ttf"), 44)
    text = "  Os negros,   mestiços, mulatos vão se arrimando com esperança à educação, às universidades. " * 3
    lines = wrap(text, font, 800)
    assert " ".join(lines) == " ".join(text.split())
    assert all(font.getlength(line) <= 800 for line in lines)
    assert len(lines) > 3


def test_wrap_keeps_a_word_wider_than_the_line_whole():
    font = ImageFont.truetype(str(FONTS / "CourierPrime-Regular.ttf"), 44)
    assert wrap("a " + "x" * 80 + " b", font, 400) == ["a", "x" * 80, "b"]


def test_overlong_excerpt_raises(tmp_path, cfg):
    body = "palavra " * 400
    note = one_note(tmp_path, body=body, excerpt=body.strip())
    with pytest.raises(CardError, match="trecho longo demais para a imagem: escolha um trecho menor"):
        instagram_card(note, cfg, FONTS)


def test_long_excerpt_shrinks_instead_of_failing(tmp_path, cfg):
    body = "palavra " * 80
    assert instagram_card(one_note(tmp_path, body=body, excerpt=body.strip()), cfg, FONTS).size == (1080, 1350)


def test_long_title_wraps(tmp_path, cfg):
    note = one_note(tmp_path, title="Um título comprido de nota que não cabe numa linha só da imagem de divulgação, de jeito nenhum")
    short = one_note(tmp_path / "b", title="Curto")
    assert (count_near(instagram_card(note, cfg, FONTS), INK, tolerance=10)
            > count_near(instagram_card(short, cfg, FONTS), INK, tolerance=10))


def test_title_longer_than_three_lines_raises(tmp_path, cfg):
    note = one_note(tmp_path, title="palavra comprida " * 20)
    with pytest.raises(CardError, match="título longo demais"):
        instagram_card(note, cfg, FONTS)
    assert og_card(note, cfg, FONTS).size == (1200, 630)        # the link preview does not carry the note title


def test_excerpt_cut_from_the_middle_is_marked(tmp_path):
    assert marked_excerpt(one_note(tmp_path)) == "[...] " + EXCERPT


def test_excerpt_that_is_a_whole_sentence_is_not_marked(tmp_path):
    assert marked_excerpt(one_note(tmp_path, excerpt="Fim da nota.")) == "Fim da nota."
    assert marked_excerpt(one_note(tmp_path / "b", excerpt="Lendo o livro, percebe-se a coincidência.")) \
        == "Lendo o livro, percebe-se a coincidência."


def test_excerpt_that_stops_mid_sentence_is_marked_at_the_end(tmp_path):
    assert marked_excerpt(one_note(tmp_path, excerpt="Lendo o livro, percebe-se")) == "Lendo o livro, percebe-se [...]"


def test_build_writes_og_png(site):
    _, out = site
    for path in ("2026/12/01/nem-tudo-era-italiano/og.png", "2026/12/02/a-social-democracia/og.png"):
        with Image.open(out / path) as image:
            assert image.size == (1200, 630) and image.format == "PNG"


def test_instagram_card_carries_the_site_name_beside_the_symbol(tmp_path, cfg):
    card = instagram_card(one_note(tmp_path), cfg, FONTS)
    name_area = (96, 96, 540, 150)                 # top left, level with the top of the symbol
    assert count_near(card, INK, name_area, tolerance=10) > 400


def test_site_card_has_only_the_symbol_and_the_site_name_centred(cfg):
    card = site_card(cfg, FONTS, (1080, 1080)).convert("RGB")
    assert card.size == (1080, 1080)
    for edge in ((0, 0, 1080, 200), (0, 880, 1080, 1080), (0, 0, 110, 1080), (970, 0, 1080, 1080)):
        assert [p for _, p in colors_of(card.crop(edge))] == [PAPER], edge
    assert count_near(card, CAP_GREEN, (200, 200, 880, 560)) > 300
    assert count_near(card, DATE_RED, tolerance=10) == 0
    left = count_near(card, INK, (200, 0, 540, 1080), tolerance=10)
    right = count_near(card, INK, (540, 0, 880, 1080), tolerance=10)
    assert left > 300 and abs(left - right) < 0.35 * max(left, right)


def test_site_card_carries_the_number_of_the_note(cfg):
    plain, one, two = (site_card(cfg, FONTS, (1200, 630), number).tobytes() for number in (None, 1, 2))
    assert len({plain, one, two}) == 3
