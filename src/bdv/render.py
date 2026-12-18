"""Builds the static site from the notes. Never deletes or overwrites: the output folder must be new or empty."""

import hashlib
import re
import shutil
from itertools import groupby
from pathlib import Path

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from bdv.cards import og_card
from bdv.config import SiteConfig, load_config
from bdv.dates import month_heading, notebook_date
from bdv.notes import Note, load_notes, to_plain_text

ABOUT_PENDING_MARK = "PENDENTE"
SENTENCE_END = re.compile(r"[.?!](?=\s+[A-ZÀ-Ý\"“‘'¿¡(\[])")
# a full stop after one of these, or after a single letter, does not end a sentence
ABBREVIATIONS = {"prof", "profa", "dr", "dra", "sr", "sra", "srta", "des", "min", "exmo", "exma", "d", "sto", "sta",
                 "art", "arts", "inc", "cf", "p", "pp", "n", "vol", "ed", "cap", "av", "gen", "cel", "cia", "ltda"}


def first_sentence(text: str) -> str:
    for match in SENTENCE_END.finditer(text):
        if match.group() == ".":
            word = re.search(r"(\w+)$", text[:match.start()])
            if word and (len(word.group(1)) == 1 or word.group(1).casefold() in ABBREVIATIONS):
                continue
        return text[:match.end()]
    return text


SERIES_PREFIX = re.compile(r"^\s*Provoca[çc][ãa]o reflexiva\s+n[º°o.]*\s*\d+\s*[-–—:]\s*", re.I)


def short_title(title: str) -> str:
    """The title without the series prefix ('Provocação reflexiva nº 1 - Cultura' -> 'Cultura')."""
    return SERIES_PREFIX.sub("", title) or title


class BuildError(Exception):
    """The site could not be built."""


def opening(note: Note, limit: int = 300) -> str:
    """The literal opening of the note: its first sentence, cut with ' [...]' if much longer than limit."""
    paragraphs = [block for block in re.split(r"\n\s*\n", note.body_md)
                  if block.strip() and not block.lstrip().startswith('<p class="dedication"')]
    first = to_plain_text(paragraphs[0]) if paragraphs else ""
    sentence = first_sentence(first)
    if len(sentence) <= limit + limit // 5:        # a sentence that ends just past the limit stays whole
        return sentence
    head = sentence[:limit]
    pause = max(head.rfind(mark) for mark in ",;:")
    if pause > limit * 0.6:                         # cut at a pause of the sentence, not in the middle of a clause
        return head[:pause] + " [...]"
    return head.rsplit(" ", 1)[0] + " [...]"


OUTSIDE_LINK = re.compile(r'<a (?=href="https?://)')


def _to_html(text: str) -> str:
    """Markdown to HTML; links to other sites open in a new tab, links inside the site do not."""
    return OUTSIDE_LINK.sub('<a target="_blank" rel="noopener" ', markdown.markdown(text))


def _inline_markdown(text: str) -> Markup:
    html = _to_html(text)
    return Markup(re.sub(r"^<p>(.*)</p>$", r"\1", html.strip(), flags=re.S))


def note_view(note: Note, cfg: SiteConfig) -> dict:
    return {
        "title": note.title,
        "short_title": short_title(note.title),
        "date": notebook_date(note.date),
        "url_path": note.url_path,
        "url": cfg.base_url + note.url_path,
        "body": Markup(_to_html(note.body_md)),
        "opening": opening(note),
        "music": note.music,
        "video": note.video,
        "works": [{
            "reference": _inline_markdown(work.reference),
            "url": work.url,
            "link_label": work.link_label,
            "cover": note.url_path + work.cover.name if work.cover else None,
        } for work in note.works],
    }


def _write(out_dir: Path, relative: str, html: str):
    target = out_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "x", encoding="utf-8", newline="\n") as f:
        f.write(html)


def build_site(root: Path, out_dir: Path) -> None:
    from bdv.feed import write_feed   # feed.py builds on note_view, so it is imported here

    root, out_dir = Path(root), Path(out_dir)
    if out_dir.exists() and any(out_dir.iterdir()):
        raise BuildError(f"output folder is not empty, refusing to write into it: {out_dir}")
    cfg = load_config(root)
    notes = load_notes(root / "notes")

    about_file = root / "content" / "sobre.md"
    about_md = about_file.read_text(encoding="utf-8") if about_file.is_file() else ABOUT_PENDING_MARK
    has_about = ABOUT_PENDING_MARK not in about_md
    blog_file = root / "content" / "sobre-este-blog.md"
    blog_md = blog_file.read_text(encoding="utf-8") if blog_file.is_file() else ABOUT_PENDING_MARK
    has_blog = ABOUT_PENDING_MARK not in blog_md

    env = Environment(loader=FileSystemLoader(root / "templates"),
                      autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    env.globals.update(cfg=cfg, has_about=has_about, has_blog=has_blog, here="", site_title=cfg.title.upper())

    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(root / "static", out_dir / "static")

    views = [note_view(note, cfg) for note in notes]
    # chat apps keep a preview image by its address, so the address carries a mark of the drawing
    drawing = hashlib.sha1()
    for part in (Path(__file__).with_name("cards.py").read_bytes(), (root / "static" / "symbol.svg").read_bytes(),
                 cfg.title.encode("utf-8")):
        drawing.update(part)
    env.globals["card_version"] = drawing.hexdigest()[:8]
    env.globals["latest_note"] = views[-1] if views else None   # pages without a card of their own share its image

    for i, (note, view) in enumerate(zip(notes, views)):
        html = env.get_template("note.html").render(
            note=view, page_url=view["url"],
            previous=views[i - 1] if i > 0 else None,
            following=views[i + 1] if i + 1 < len(views) else None)
        _write(out_dir, note.url_path.strip("/") + "/index.html", html)
        with open(out_dir / note.url_path.strip("/") / "og.png", "xb") as f:
            og_card(note, cfg, root / "static" / "fonts", number=i + 1).save(f, "PNG", optimize=True)
        for photo in sorted(note.source_dir.glob("*.jpg")):
            with open(out_dir / note.url_path.strip("/") / photo.name, "xb") as f:
                f.write(photo.read_bytes())
        for work in note.works:
            if work.cover:
                target = out_dir / note.url_path.strip("/") / work.cover.name
                if not target.exists():           # two works of one note may share a cover
                    with open(target, "xb") as f:
                        f.write(work.cover.read_bytes())

    latest = views[-1] if views else None
    earlier = views[-2::-1][:cfg.home_previous_count]
    _write(out_dir, "index.html", env.get_template("home.html").render(
        note=latest, earlier=earlier, page_url=cfg.base_url + "/"))

    months = [{"heading": month_heading(group_notes[0].date),
               "notes": [views[notes.index(n)] for n in group_notes]}
              for _, group in groupby(reversed(notes), key=lambda n: (n.date.year, n.date.month))
              for group_notes in [list(group)]]
    _write(out_dir, "notas/index.html", env.get_template("all.html").render(
        months=months, page_url=cfg.base_url + "/notas/"))

    if has_about:
        _write(out_dir, "sobre/index.html", env.get_template("about.html").render(
            body=Markup(_to_html(about_md)), page_url=cfg.base_url + "/sobre/",
            page_title="Sobre o autor", here="author"))
    if has_blog:
        _write(out_dir, "sobre-este-blog/index.html", env.get_template("about.html").render(
            body=Markup(_to_html(blog_md)), page_url=cfg.base_url + "/sobre-este-blog/",
            page_title="Sobre este blog", here="blog"))

    write_feed(notes, cfg, out_dir)
