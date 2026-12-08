"""Draws the two images that go out with a note: the Instagram card and the link-preview card."""

import re
from functools import lru_cache
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from bdv.config import SiteConfig
from bdv.dates import notebook_date
from bdv.notes import Note, normalize_space

PAPER, INK, DATE_RED = "#efeee9", "#222222", "#8a2b22"
MARGIN = 96
HEAD_FONT, BODY_FONT = "SpecialElite-Regular.ttf", "CourierPrime-Regular.ttf"
EXCERPT_SIZES = range(44, 28, -2)          # 44 px down to 30 px
SENTENCE_ENDS = ".?!…"
CLOSERS = "\"”’')»]"
SVG = "{http://www.w3.org/2000/svg}"
SYMBOL_GROUP_INK = {"crown": "cap", "brim": "cap", "details": "cap", "flag-patch": "flag", "star": "star"}


class CardError(Exception):
    """The note does not fit the image."""


def wrap(text: str, font, max_width: int) -> list[str]:
    """Breaks at spaces only, never inside a word."""
    lines: list[str] = []
    for word in text.split():
        if lines and font.getlength(lines[-1] + " " + word) <= max_width:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines


def marked_excerpt(note: Note) -> str:
    """The author's excerpt, word for word, with [...] where it was cut out of a sentence."""
    excerpt, text = normalize_space(note.excerpt), note.plain_text
    start = text.find(excerpt)
    before = text[:start].rstrip().rstrip(CLOSERS) if start > 0 else ""
    after = text[start + len(excerpt):].strip() if start >= 0 else ""
    cut_at_start = bool(before) and before[-1] not in SENTENCE_ENDS
    cut_at_end = bool(after) and excerpt.rstrip(CLOSERS)[-1:] not in SENTENCE_ENDS
    return ("[...] " if cut_at_start else "") + excerpt + (" [...]" if cut_at_end else "")


def symbol_image(svg_path: Path, width: int) -> Image.Image:
    """The approved symbol, drawn from its own file (filled polygons only), on a transparent ground."""
    return _draw_symbol(Path(svg_path).read_text(encoding="utf-8"), width).copy()


@lru_cache(maxsize=8)
def _draw_symbol(source: str, width: int) -> Image.Image:
    inks = dict(re.findall(r"--(cap|flag|star):\s*(#[0-9A-Fa-f]{6})", source))
    shapes: list[tuple[str, list[tuple[float, float]]]] = []

    def collect(element, ink):
        ink = SYMBOL_GROUP_INK.get(element.get("id"), ink)
        if element.tag == SVG + "path":
            if not re.fullmatch(r"[MLZ0-9.\-\s,]*", element.get("d")):
                raise CardError("the symbol uses a drawing command this program cannot draw")
            for sub in element.get("d").split("M")[1:]:
                numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", sub)]
                shapes.append((ink, list(zip(numbers[0::2], numbers[1::2]))))
        for child in element:
            collect(child, ink)

    collect(ET.fromstring(source), "cap")
    xs = [x for _, points in shapes for x, _ in points]
    ys = [y for _, points in shapes for _, y in points]
    pad = 6
    left, top = min(xs) - pad, min(ys) - pad
    scale = width / (max(xs) + pad - left)
    height = round((max(ys) + pad - top) * scale)
    over = 4                                # draw large, then reduce, for smooth edges
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for name in ("cap", "flag", "star"):
        mask = Image.new("L", (width * over, height * over), 0)
        pen = ImageDraw.Draw(mask)
        for ink, points in shapes:
            if ink == name and len(points) >= 3:
                pen.polygon([((x - left) * scale * over, (y - top) * scale * over) for x, y in points], fill=255)
        layer = Image.new("RGBA", (width, height), inks[name])
        layer.putalpha(mask.resize((width, height), Image.LANCZOS))
        image = Image.alpha_composite(image, layer)
    return image


def _font(fonts_dir: Path, name: str, size: int):
    return ImageFont.truetype(str(Path(fonts_dir) / name), size)


def _sheet(size, note: Note, fonts_dir: Path, *, symbol_width, date_size, title_sizes):
    """The part both cards share: paper, symbol at the top right, date, underlined title. Returns the next y."""
    width, _ = size
    image = Image.new("RGB", size, PAPER)
    draw = ImageDraw.Draw(image)
    symbol = symbol_image(Path(fonts_dir).parent / "symbol.svg", symbol_width)
    image.paste(symbol, (width - MARGIN - symbol.width, MARGIN), symbol)
    head_bottom = MARGIN + symbol.height
    draw.text((MARGIN, head_bottom - 6), notebook_date(note.date), font=_font(fonts_dir, HEAD_FONT, date_size),
              fill=DATE_RED, anchor="ls")

    for title_size in title_sizes:
        font = _font(fonts_dir, HEAD_FONT, title_size)
        lines = wrap(note.title, font, width - 2 * MARGIN)
        if len(lines) <= 3 and all(font.getlength(line) <= width - 2 * MARGIN for line in lines):
            break
    else:
        raise CardError("título longo demais para a imagem: não cabe em três linhas")
    line_height = round(title_size * 1.34)
    y = head_bottom + round(title_size * 0.55)
    for line in lines:
        baseline = y + title_size
        draw.text((MARGIN, baseline), line, font=font, fill=INK, anchor="ls")
        draw.line([(MARGIN, baseline + 12), (MARGIN + font.getlength(line), baseline + 12)], fill=INK, width=3)
        y += line_height
    return image, draw, y


def _footer(draw, size, fonts_dir: Path, left: str, right: str, right_font: str, text_size: int) -> int:
    """Black rule with one text at each end. Returns the y of the rule."""
    width, height = size
    rule = height - MARGIN - round(text_size * 1.9)
    draw.line([(MARGIN, rule), (width - MARGIN, rule)], fill=INK, width=4)
    baseline = height - MARGIN - 8
    draw.text((MARGIN, baseline), left, font=_font(fonts_dir, BODY_FONT, text_size), fill=INK, anchor="ls")
    draw.text((width - MARGIN, baseline), right, font=_font(fonts_dir, right_font, text_size), fill=INK, anchor="rs")
    return rule


def instagram_card(note: Note, cfg: SiteConfig, fonts_dir: Path) -> Image.Image:
    size = (1080, 1350)
    image, draw, y = _sheet(size, note, fonts_dir, symbol_width=260, date_size=46, title_sizes=range(54, 34, -4))
    draw.text((MARGIN, MARGIN + 40), cfg.title.upper(), font=_font(fonts_dir, HEAD_FONT, 38),
              fill=INK, anchor="ls")              # the site name, level with the symbol
    address = re.sub(r"^https?://", "", cfg.base_url)
    rule = _footer(draw, size, fonts_dir, cfg.signature, address, BODY_FONT, 32)

    top, bottom = y + 40, rule - 40
    text, max_width = marked_excerpt(note), size[0] - 2 * MARGIN
    for text_size in EXCERPT_SIZES:
        font = _font(fonts_dir, BODY_FONT, text_size)
        lines = wrap(text, font, max_width)
        line_height = round(text_size * 1.7)
        if len(lines) * line_height <= bottom - top and all(font.getlength(line) <= max_width for line in lines):
            break
    else:
        raise CardError("trecho longo demais para a imagem: escolha um trecho menor")
    baseline = top + (bottom - top - len(lines) * line_height) // 2 + text_size
    for line in lines:
        draw.text((MARGIN, baseline), line, font=font, fill=INK, anchor="ls")
        baseline += line_height
    return image


def site_card(cfg: SiteConfig, fonts_dir: Path, size: tuple[int, int], number: int | None = None) -> Image.Image:
    """The symbol, the site name and, when given, the number of the note, centred."""
    width, height = size
    unit = min(width, height)                  # everything stays inside the middle square
    image = Image.new("RGB", size, PAPER)
    draw = ImageDraw.Draw(image)
    symbol = symbol_image(Path(fonts_dir).parent / "symbol.svg", round(unit * 0.54))
    text_size, gap = round(unit * 0.095), round(unit * 0.09)
    font = _font(fonts_dir, HEAD_FONT, text_size)
    number_size, number_gap = (round(unit * 0.07), round(unit * 0.06)) if number else (0, 0)
    top = (height - (symbol.height + gap + text_size + number_gap + number_size)) // 2
    image.paste(symbol, ((width - symbol.width) // 2, top), symbol)
    baseline = top + symbol.height + gap + text_size
    draw.text((width / 2, baseline), cfg.title.upper(), font=font, fill=INK, anchor="ms")
    if number:
        draw.text((width / 2, baseline + number_gap + number_size), f"nº {number}",
                  font=_font(fonts_dir, HEAD_FONT, number_size), fill=DATE_RED, anchor="ms")
    return image


def og_card(note: Note, cfg: SiteConfig, fonts_dir: Path, number: int | None = None) -> Image.Image:
    """Link preview (wide; chat apps crop it to the middle square)."""
    return site_card(cfg, fonts_dir, (1200, 630), number)
