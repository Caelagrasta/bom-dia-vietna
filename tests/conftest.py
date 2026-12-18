from datetime import date as date_type
from pathlib import Path

import pytest
import yaml

DEFAULT_BODY = "Primeira frase da nota. Segunda frase, com *itálico* no meio."
DEFAULT_EXCERPT = "Primeira frase da nota."


def make_note(notes_dir, *, folder=None, date="2026-12-01", order=1, title="Nota de teste",
              slug="nota-de-teste", body=DEFAULT_BODY, excerpt=DEFAULT_EXCERPT, works=None, music=None,
              video=None, drop=(), files=()):
    """Write one note folder under notes_dir and return its path."""
    year, month, _ = date.split("-")
    note_dir = Path(notes_dir) / year / month / (folder or f"{date}-{slug}")
    note_dir.mkdir(parents=True)
    meta = {
        "date": date_type.fromisoformat(date),
        "order": order,
        "title": title,
        "slug": slug,
        "excerpt": excerpt,
    }
    if works is not None:
        meta["works"] = works
    if music is not None:
        meta["music"] = music
    if video is not None:
        meta["video"] = video
    for key in drop:
        del meta[key]
    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False)
    (note_dir / "index.md").write_text(f"---\n{front}---\n{body}\n", encoding="utf-8")
    for name in files:
        (note_dir / name).write_bytes(b"fake image")
    return note_dir


@pytest.fixture
def notes_dir(tmp_path):
    path = tmp_path / "notes"
    path.mkdir()
    return path
