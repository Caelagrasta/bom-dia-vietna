"""Command line: python -m bdv <command>, run from the project folder."""

import argparse
import re
import sys
import tempfile
from pathlib import Path

from bdv.cards import CardError, instagram_card, site_card
from bdv.config import load_config
from bdv.importer import docx_to_markdown, find_doubts
from bdv.notes import NoteError, load_notes
from bdv.render import BuildError, build_site
from bdv.safety import SafetyError, check_git_identity, fresh_dir
from bdv.social import instagram_caption, message


def _check(root: Path, args) -> None:
    notes = load_notes(root / "notes")
    check_git_identity(root)
    count = "1 nota válida" if len(notes) == 1 else f"{len(notes)} notas válidas"
    print(f"tudo certo: {count}; identidade de commit conferida")


def _build(root: Path, args) -> None:
    build_site(root, Path(args.out))
    print(Path(args.out).resolve())


def _preview(root: Path, args) -> None:
    out = Path(tempfile.mkdtemp(prefix="bdv-preview-"))
    build_site(root, out)
    print(out / "index.html")
    print(f"para ver no navegador: python -m http.server 8000 --bind 127.0.0.1 --directory \"{out}\"")
    print("e abra http://127.0.0.1:8000/")


def _doubts(root: Path, args) -> None:
    path = Path(args.file)
    if path.suffix.lower() == ".docx":
        text = docx_to_markdown(path)
    else:
        text = re.sub(r"\A---\r?\n.*?\r?\n---\r?\n", "", path.read_text(encoding="utf-8"), flags=re.S)
    doubts = find_doubts(text)
    for doubt in doubts:
        print("-", doubt)
    count = "1 dúvida" if len(doubts) == 1 else f"{len(doubts)} dúvidas"
    print(f"{count} a conferir com o autor" if doubts else "nenhuma dúvida encontrada")


def _pieces(root: Path, args) -> None:
    notes = {note.source_dir.name: note for note in load_notes(root / "notes")}   # oldest first
    if args.note not in notes:
        raise NoteError(f"no note folder named {args.note}; existing: {', '.join(sorted(notes)) or 'none'}")
    note, cfg = notes[args.note], load_config(root)
    number = list(notes).index(args.note) + 1
    try:
        card = instagram_card(note, cfg, root / "static" / "fonts")   # the optional piece: it may not fit
        refusal = None
    except CardError as error:
        card, refusal = None, error
    out = fresh_dir(root / "divulgacao" / args.note)
    with open(out / "capa-de-divulgacao.png", "xb") as f:
        site_card(cfg, root / "static" / "fonts", (1080, 1080), number).save(f, "PNG", optimize=True)
    if card is not None:
        with open(out / "imagem-com-trecho.png", "xb") as f:
            card.save(f, "PNG", optimize=True)
    for name, text in (("mensagem.txt", message(note, cfg)), ("legenda-instagram.txt", instagram_caption(note, cfg))):
        with open(out / name, "x", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(out)
    if refusal is not None:
        print(f"aviso: imagem-com-trecho.png não foi gerada ({refusal}); as outras peças estão completas")


def main(argv=None, root: Path | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="bdv", description="Bom dia, Vietnã: site tools")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="validate every note and the commit identity").set_defaults(run=_check)
    build = commands.add_parser("build", help="build the site into a new or empty folder")
    build.add_argument("--out", required=True)
    build.set_defaults(run=_build)
    commands.add_parser("preview", help="build the site into a new temp folder").set_defaults(run=_preview)
    doubts = commands.add_parser("doubts", help="report possible typing slips in a .docx or .md")
    doubts.add_argument("file")
    doubts.set_defaults(run=_doubts)
    pieces = commands.add_parser("pieces", help="write the image and texts that go out with a note")
    pieces.add_argument("note", help="note folder name: YYYY-MM-DD-slug")
    pieces.set_defaults(run=_pieces)
    args = parser.parse_args(argv)
    try:
        args.run(Path(root) if root else Path.cwd(), args)
    except (NoteError, BuildError, CardError, SafetyError, OSError) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1
    return 0
