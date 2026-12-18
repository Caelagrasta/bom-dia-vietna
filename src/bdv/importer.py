"""Entry of a new note: reads the typed .docx, reports typing doubts, creates the note folder.

Nothing here corrects the author's text, and nothing here overwrites or deletes a file."""

import re
import unicodedata
from datetime import date
from pathlib import Path

import docx
import yaml
from docx.oxml.ns import qn
from docx.text.run import Run

from bdv.notes import SLUG_PATTERN, WORK_KINDS, NoteError, load_notes, normalize_space, to_plain_text, parse_music, parse_video

CONTEXT = 40
PAIRS = {"(": ")", "[": "]", "{": "}", "“": "”", "«": "»"}


def escape_markdown(paragraph: str) -> str:
    """Escapes what Markdown would interpret, so the typed text shows on the site exactly as typed."""
    text = paragraph.replace("\\", "\\\\")
    text = re.sub(r"([*_`\[\]])", r"\\\1", text)
    text = re.sub(r"&(?=#?\w+;)", "&amp;", text)
    text = text.replace("<", "&lt;")
    return _escape_line_starts(text)


def _escape_line_starts(text: str) -> str:
    text = re.sub(r"^(\s*)([#>+\-])", r"\1\\\2", text, flags=re.M)
    return re.sub(r"^(\s*\d+)([.)])", r"\1\\\2", text, flags=re.M)


def _is_italic(run: Run, paragraph) -> bool:
    if run.italic is not None:
        return run.italic
    return bool((run.style is not None and run.style.font.italic) or paragraph.style.font.italic)


def _paragraph_to_markdown(paragraph) -> str:
    pieces: list[list] = []                       # [text, italic], neighbours of the same kind merged
    for item in paragraph.iter_inner_content():
        for run in ([item] if isinstance(item, Run) else item.runs):
            if not run.text:
                continue
            italic = _is_italic(run, paragraph)
            if pieces and pieces[-1][1] == italic:
                pieces[-1][0] += run.text
            else:
                pieces.append([run.text, italic])
    out = []
    for text, italic in pieces:
        escaped = re.sub(r"([*_`\[\]])", r"\\\1", text.replace("\\", "\\\\"))
        escaped = re.sub(r"&(?=#?\w+;)", "&amp;", escaped).replace("<", "&lt;")
        core = escaped.strip()
        if italic and core:                       # spaces stay outside the marks, or Markdown ignores them
            lead = escaped[:len(escaped) - len(escaped.lstrip())]
            trail = escaped[len(escaped.rstrip()):]
            escaped = f"{lead}*{core}*{trail}"
        out.append(escaped)
    return _escape_line_starts("".join(out).strip())


def docx_to_markdown(path: Path) -> str:
    """One block per paragraph, blank line between them; italics become *...*; no other character changes."""
    document = docx.Document(str(path))
    _refuse_unreachable_text(document)
    blocks = [_paragraph_to_markdown(p) for p in document.paragraphs]
    return "\n\n".join(block for block in blocks if block)


def _refuse_unreachable_text(document) -> None:
    """Tracked insertions, tables, text boxes and the like hold words this conversion would drop in silence."""
    body = document.element.body
    if next(body.iter(qn("w:footnoteReference"), qn("w:endnoteReference")), None) is not None:
        raise NoteError("o documento tem nota de rodapé, que a conversão não lê: "
                        "passe o texto da nota para o corpo e salve de novo")
    reached = {t for p in document.paragraphs for item in p.iter_inner_content()      # the elements stay alive
               for run in ([item] if isinstance(item, Run) else item.runs) for t in run._r.iter(qn("w:t"))}
    lost = [t.text for t in body.iter(qn("w:t")) if t not in reached and (t.text or "").strip()]
    if lost:
        sample = " | ".join(text.strip() for text in lost[:3])
        raise NoteError("o documento tem texto que a conversão não alcança (alteração controlada, tabela ou caixa "
                        f"de texto): «{sample}». No Word, aceite as alterações, tire o texto da tabela e salve de novo")


def _around(text: str, start: int, end: int) -> str:
    return "…" + text[max(0, start - CONTEXT):end + CONTEXT].replace("\n", " ") + "…"


def find_doubts(text: str) -> list[str]:
    """Reports what may be a typing slip, each with its surrounding text. Never corrects anything."""
    found: list[tuple[int, str]] = []
    offset = 0
    for block in re.split(r"(\n\s*\n)", text):
        open_marks: list[tuple[str, int]] = []
        quotes = []
        for i, ch in enumerate(block):
            at = offset + i
            if ch in PAIRS:
                open_marks.append((ch, at))
            elif ch in PAIRS.values():
                if open_marks and PAIRS[open_marks[-1][0]] == ch:
                    open_marks.pop()
                else:
                    found.append((at, f"«{ch}» sem par (fecha sem abrir): {_around(text, at, at + 1)}"))
            elif ch == '"':
                quotes.append(at)
        for ch, at in open_marks:
            found.append((at, f"«{ch}» sem par (abre e não fecha): {_around(text, at, at + 1)}"))
        if len(quotes) % 2:
            at = quotes[-1]
            found.append((at, f"aspas sem par neste parágrafo: {_around(text, at, at + 1)}"))
        offset += len(block)
    checks = (
        (r"\b(\w+)[ \t]+\1\b", "palavra repetida em sequência", re.I),
        (r"[ \t]+(?:[,;:]|\.(?!\.))", "espaço antes de pontuação", 0),
        (r"(?<=\S) {2,}(?=\S)", "dois espaços seguidos", 0),
    )
    for pattern, label, flags in checks:
        for match in re.finditer(pattern, text, flags):
            found.append((match.start(), f"{label}: {_around(text, match.start(), match.end())}"))
    return [message for _, message in sorted(found, key=lambda item: item[0])]


def slugify(title: str) -> str:
    plain = unicodedata.normalize("NFKD", title)
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def _check_before_writing(root: Path, folder: Path, *, note_date, order, title, slug, body_md, excerpt,
                          works, cover_files, music, video=None):
    def fail(message):
        raise NoteError(f"{folder.name}: {message} (nothing was written)")

    if not SLUG_PATTERN.match(slug):
        fail(f"slug must be lowercase letters, digits and hyphens, got {slug!r}")
    if isinstance(order, bool) or not isinstance(order, int) or order < 1:
        fail(f"order must be a positive integer, got {order!r}")
    if not title.strip():
        fail("missing title")
    if not excerpt.strip() or normalize_space(excerpt) not in to_plain_text(body_md):
        fail("excerpt is not a literal passage of the note's text")
    names = [Path(f).name for f in cover_files]
    for name in names:
        if names.count(name) > 1:
            fail(f"two cover files share the name {name}")
    for source in cover_files:
        if not Path(source).is_file():
            fail(f"cover file not found: {source}")
    for work in works:
        if work.get("kind") not in WORK_KINDS:
            fail(f"work kind must be one of {sorted(WORK_KINDS)}, got {work.get('kind')!r}")
        if not str(work.get("reference") or "").strip():
            fail("work is missing its reference")
        if not work.get("url") and work.get("link_unavailable") is not True:
            fail("work is missing its url (set link_unavailable: true only if no link exists)")
        if work.get("cover") and work["cover"] not in names:
            fail(f"work cover file was not given: {work['cover']}")
    if music is not None:
        try:
            parse_music(music)
        except ValueError as error:
            fail(str(error))
    if video is not None:
        try:
            parse_video(video)
        except ValueError as error:
            fail(str(error))
    if (root / "notes").is_dir():
        for other in load_notes(root / "notes"):
            if other.date == note_date and other.order == order:
                fail(f"another note of {note_date.isoformat()} already has order {order}: {other.source_dir.name}")


def create_note(root: Path, *, note_date: date, order: int, title: str, slug: str, body_md: str,
                excerpt: str, works: list[dict], cover_files: list[Path],
                music: dict | None = None, video: dict | None = None) -> Path:
    """Creates notes/YYYY/MM/YYYY-MM-DD-slug/ with index.md and the covers. An existing folder is an error."""
    root = Path(root)
    folder = root / "notes" / f"{note_date:%Y}" / f"{note_date:%m}" / f"{note_date.isoformat()}-{slug}"
    if folder.exists():
        raise FileExistsError(f"note folder already exists, refusing to touch it: {folder}")
    _check_before_writing(root, folder, note_date=note_date, order=order, title=title, slug=slug,
                          body_md=body_md, excerpt=excerpt, works=works, cover_files=cover_files,
                          music=music, video=video)

    folder.mkdir(parents=True)
    meta = {"date": note_date, "order": order, "title": title.strip(), "slug": slug, "excerpt": excerpt.strip()}
    if music:
        meta["music"] = music
    if video:
        meta["video"] = video
    if works:
        meta["works"] = works
    header = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=1000)
    with open(folder / "index.md", "x", encoding="utf-8", newline="\n") as f:
        f.write(f"---\n{header}---\n{body_md.strip()}\n")
    for source in cover_files:
        with open(folder / Path(source).name, "xb") as target:
            target.write(Path(source).read_bytes())

    try:
        load_notes(root / "notes")
    except NoteError as error:
        raise NoteError(f"the note was written to {folder} but did not pass validation: {error} "
                        f"(nothing was deleted; fix the files by hand)") from error
    return folder
