from datetime import date

import pytest

from bdv.importer import create_note
from bdv.notes import NoteError, load_notes
from bdv.render import build_site
from conftest import make_note
from test_render import Tags, make_root, read

FILM = {"title": "Bets nunca mais", "credit": "Galãs Feios", "url": "https://www.youtube.com/watch?v=JohW-DtuHeY"}
SONG = {"title": "Mama África", "artist": "Chico César", "url": "https://www.youtube.com/watch?v=RhJvDu8fmsQ"}


def test_video_link_loses_its_tracking(notes_dir):
    make_note(notes_dir, video={**FILM, "url": "https://youtu.be/JohW-DtuHeY?si=rastreio"})
    video = load_notes(notes_dir)[0].video
    assert video.url == FILM["url"]
    assert video.embed_url == "https://www.youtube-nocookie.com/embed/JohW-DtuHeY"
    assert (video.title, video.credit) == ("Bets nunca mais", "Galãs Feios")


@pytest.mark.parametrize("change", [
    {"title": ""}, {"credit": None}, {"url": None}, {"url": "javascript:alert(1)"},
    {"url": "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"},
    {"url": "https://www.youtube.com/watch?v=curto"},
])
def test_bad_video_is_refused(notes_dir, change):
    make_note(notes_dir, video={**FILM, **change})
    with pytest.raises(NoteError, match="video"):
        load_notes(notes_dir)


def test_video_comes_closed_after_the_text_and_the_feed_has_a_link(tmp_path):
    root = make_root(tmp_path)
    make_note(root / "notes", music=SONG, video=FILM)
    build_site(root, tmp_path / "out")
    html = read(tmp_path / "out" / "2026/12/01/nota-de-teste/index.html")
    tags = Tags(html)
    assert len(tags.all("details")) == 2
    assert all("open" not in d for d in tags.all("details"))
    assert all(f["loading"] == "lazy" for f in tags.all("iframe"))
    assert "<script" not in html and "autoplay" not in html
    assert html.index('class="note-body"') < html.index("PARA ASSISTIR")
    assert "Bets nunca mais, Galãs Feios" in html
    feed = read(tmp_path / "out" / "feed.xml")
    assert FILM["url"] in feed and "iframe" not in feed


def test_note_without_video_has_no_video_block(tmp_path):
    root = make_root(tmp_path)
    make_note(root / "notes", music=SONG)
    build_site(root, tmp_path / "out")
    assert "PARA ASSISTIR" not in read(tmp_path / "out" / "2026/12/01/nota-de-teste/index.html")


def test_create_note_keeps_the_video_and_refuses_a_bad_one(tmp_path):
    args = dict(note_date=date(2026, 12, 1), order=1, title="Nota", slug="nota", body_md="Texto da nota.",
                excerpt="Texto da nota.", works=[], cover_files=[])
    with pytest.raises(NoteError, match="video"):
        create_note(tmp_path, **args, video={**FILM, "url": "https://exemplo.test/"})
    assert not (tmp_path / "notes").exists()
    create_note(tmp_path, **args, video=FILM)
    assert load_notes(tmp_path / "notes")[0].video.credit == "Galãs Feios"
