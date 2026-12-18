"""Notes: one folder per note, an index.md with a YAML header and the author's text."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

import markdown
import yaml

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
WORK_KINDS = {"book": "comprar o livro", "article": "ler o texto"}
YOUTUBE_LINK = re.compile(
    r"^https://(?:(?:www\.|m\.|music\.)?youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/)|youtu\.be/)"
    r"([\w-]{11})(?![\w-])", re.ASCII)
SPOTIFY_LINK = re.compile(r"^https://open\.spotify\.com/(?:intl-[a-z]+/)?track/([A-Za-z0-9]{22})(?![A-Za-z0-9])")
REQUIRED_FIELDS = ("date", "order", "title", "slug", "excerpt")


class NoteError(Exception):
    """A note is malformed. The message names the folder and the field."""


@dataclass(frozen=True)
class Work:
    kind: str
    reference: str
    url: str | None
    cover: Path | None
    link_unavailable: bool

    @property
    def link_label(self) -> str:
        return WORK_KINDS[self.kind]


@dataclass(frozen=True)
class Music:
    """The song to hear while reading. Only the code of the song is kept, never the tracking in the pasted link."""
    title: str
    artist: str
    service: str
    code: str

    @property
    def url(self) -> str:
        if self.service == "YouTube":
            return f"https://www.youtube.com/watch?v={self.code}"
        return f"https://open.spotify.com/track/{self.code}"

    @property
    def embed_url(self) -> str:
        if self.service == "YouTube":
            return f"https://www.youtube-nocookie.com/embed/{self.code}"
        return f"https://open.spotify.com/embed/track/{self.code}"


@dataclass(frozen=True)
class Video:
    """A YouTube video shown after the text. Only the code of the video is kept, never the tracking in the pasted link."""
    title: str
    credit: str
    code: str

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.code}"

    @property
    def embed_url(self) -> str:
        return f"https://www.youtube-nocookie.com/embed/{self.code}"


@dataclass(frozen=True)
class Note:
    date: date
    order: int
    title: str
    slug: str
    excerpt: str
    works: list[Work]
    body_md: str
    source_dir: Path = field(compare=False)
    music: Music | None = None
    video: Video | None = None

    @property
    def url_path(self) -> str:
        return f"/{self.date:%Y/%m/%d}/{self.slug}/"

    @property
    def plain_text(self) -> str:
        return to_plain_text(self.body_md)


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def normalize_space(text: str) -> str:
    return " ".join(text.split())


def to_plain_text(body_md: str) -> str:
    """The text a reader sees: no markup, whitespace collapsed."""
    extractor = _TextExtractor()
    extractor.feed(markdown.markdown(body_md))
    extractor.close()
    return normalize_space("".join(extractor.parts))   # the parser already decoded the entities


def _fail(note_dir: Path, message: str):
    raise NoteError(f"{note_dir.name}: {message}")


def _split_front_matter(note_dir: Path, text: str) -> tuple[dict, str]:
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", text, re.S)
    if not match:
        _fail(note_dir, "index.md has no YAML header between '---' lines")
    try:
        meta = yaml.safe_load(match.group(1))
    except yaml.YAMLError as error:
        _fail(note_dir, f"invalid YAML header: {error}")
    if not isinstance(meta, dict):
        _fail(note_dir, "YAML header must be a mapping of fields")
    return meta, match.group(2)


def _parse_date(note_dir: Path, value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        _fail(note_dir, f"date must be YYYY-MM-DD, got {value!r}")


def _parse_work(note_dir: Path, raw) -> Work:
    if not isinstance(raw, dict):
        _fail(note_dir, "each item of works must be a mapping")
    kind = raw.get("kind")
    if kind not in WORK_KINDS:
        _fail(note_dir, f"work kind must be one of {sorted(WORK_KINDS)}, got {kind!r}")
    reference = raw.get("reference")
    if not isinstance(reference, str) or not reference.strip():
        _fail(note_dir, "work is missing its reference")
    link_unavailable = raw.get("link_unavailable") is True
    url = raw.get("url") or None
    if url is None and not link_unavailable:
        _fail(note_dir, "work is missing its url (set link_unavailable: true only if no link exists)")
    cover = None
    if raw.get("cover"):
        cover = note_dir / str(raw["cover"])
        if not cover.is_file():
            _fail(note_dir, f"work cover file not found: {raw['cover']}")
    return Work(kind=kind, reference=reference.strip(), url=url, cover=cover,
                link_unavailable=link_unavailable)


def parse_music(raw) -> Music:
    """Raises ValueError, with the reason, if the song is malformed."""
    if not isinstance(raw, dict):
        raise ValueError("music must be a mapping")
    for name in ("title", "artist", "url"):
        if not isinstance(raw.get(name), str) or not raw[name].strip():
            raise ValueError(f"music is missing its {name}")
    for service, pattern in (("YouTube", YOUTUBE_LINK), ("Spotify", SPOTIFY_LINK)):
        match = pattern.match(raw["url"].strip())
        if match:
            return Music(title=raw["title"].strip(), artist=raw["artist"].strip(),
                         service=service, code=match.group(1))
    raise ValueError(f"music url must be a YouTube video or a Spotify track, got {raw['url']!r}")


def parse_video(raw) -> Video:
    """Raises ValueError, with the reason, if the video is malformed."""
    if not isinstance(raw, dict):
        raise ValueError("video must be a mapping")
    for name in ("title", "credit", "url"):
        if not isinstance(raw.get(name), str) or not raw[name].strip():
            raise ValueError(f"video is missing its {name}")
    match = YOUTUBE_LINK.match(raw["url"].strip())
    if not match:
        raise ValueError(f"video url must be a YouTube video, got {raw['url']!r}")
    return Video(title=raw["title"].strip(), credit=raw["credit"].strip(), code=match.group(1))


def _load_note(note_dir: Path) -> Note:
    meta, body = _split_front_matter(note_dir, (note_dir / "index.md").read_text(encoding="utf-8"))
    for name in REQUIRED_FIELDS:
        if meta.get(name) in (None, ""):
            _fail(note_dir, f"missing required field: {name}")
    slug = str(meta["slug"])
    if not SLUG_PATTERN.match(slug):
        _fail(note_dir, f"slug must be lowercase letters, digits and hyphens, got {slug!r}")
    if isinstance(meta["order"], bool) or not isinstance(meta["order"], int) or meta["order"] < 1:
        _fail(note_dir, f"order must be a positive integer, got {meta['order']!r}")
    works_raw = meta.get("works") or []
    if not isinstance(works_raw, list):
        _fail(note_dir, "works must be a list")
    music = None
    if meta.get("music") is not None:
        try:
            music = parse_music(meta["music"])
        except ValueError as error:
            _fail(note_dir, str(error))
    video = None
    if meta.get("video") is not None:
        try:
            video = parse_video(meta["video"])
        except ValueError as error:
            _fail(note_dir, str(error))
    note = Note(
        date=_parse_date(note_dir, meta["date"]),
        order=meta["order"],
        title=str(meta["title"]).strip(),
        slug=slug,
        excerpt=str(meta["excerpt"]).strip(),
        works=[_parse_work(note_dir, raw) for raw in works_raw],
        body_md=body,
        source_dir=note_dir,
        music=music,
        video=video,
    )
    if normalize_space(note.excerpt) not in note.plain_text:
        _fail(note_dir, "excerpt is not a literal passage of the note's text")
    return note


def _check_unique(notes: list[Note]):
    for label, key in (("slug", lambda n: (n.date, n.slug)), ("order", lambda n: (n.date, n.order))):
        seen: dict = {}
        for note in notes:
            other = seen.setdefault(key(note), note)
            if other is not note:
                raise NoteError(
                    f"two notes of {note.date.isoformat()} share the same {label}: "
                    f"{other.source_dir.name} and {note.source_dir.name}")


def load_notes(notes_dir: Path) -> list[Note]:
    """All notes under notes_dir, validated, oldest first (by date, then order within the day)."""
    folders = sorted(p.parent for p in Path(notes_dir).rglob("index.md"))
    notes = [_load_note(folder) for folder in folders]
    _check_unique(notes)
    return sorted(notes, key=lambda n: (n.date, n.order))
