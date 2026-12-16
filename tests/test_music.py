from datetime import date

import pytest

from bdv.importer import create_note
from bdv.notes import NoteError, load_notes
from bdv.render import build_site
from conftest import make_note
from test_render import Tags, make_root, read

SONG = {"title": "Mama África", "artist": "Chico César", "url": "https://www.youtube.com/watch?v=RhJvDu8fmsQ"}
TRACK = "4uLU6hMCjMI75M1A2tKUQC"


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=RhJvDu8fmsQ",
    "https://www.youtube.com/watch?list=PLabc&v=RhJvDu8fmsQ&t=10s",
    "https://youtu.be/RhJvDu8fmsQ?si=rastreio",
    "https://music.youtube.com/watch?v=RhJvDu8fmsQ",
])
def test_youtube_links(notes_dir, url):
    make_note(notes_dir, music={**SONG, "url": url})
    music = load_notes(notes_dir)[0].music
    assert music.url == SONG["url"]
    assert music.embed_url == "https://www.youtube-nocookie.com/embed/RhJvDu8fmsQ"


def test_spotify_link_loses_its_tracking(notes_dir):
    make_note(notes_dir, music={**SONG, "url": f"https://open.spotify.com/intl-pt/track/{TRACK}?si=rastreio"})
    music = load_notes(notes_dir)[0].music
    assert music.url == f"https://open.spotify.com/track/{TRACK}"
    assert music.embed_url == f"https://open.spotify.com/embed/track/{TRACK}"


@pytest.mark.parametrize("change", [
    {"title": ""}, {"artist": None}, {"url": None}, {"url": "javascript:alert(1)"},
    {"url": "https://www.google.com/search?q=mama+africa"},
    {"url": "https://youtube.com.exemplo.test/watch?v=RhJvDu8fmsQ"},
    {"url": "https://www.youtube.com/watch?v=curto"},
])
def test_bad_music_is_refused(notes_dir, change):
    make_note(notes_dir, music={**SONG, **change})
    with pytest.raises(NoteError, match="music"):
        load_notes(notes_dir)


def test_page_has_a_closed_player_and_the_feed_a_link(tmp_path):
    root = make_root(tmp_path)
    make_note(root / "notes", music=SONG)
    build_site(root, tmp_path / "out")
    for page in ("index.html", "2026/12/01/nota-de-teste/index.html"):
        html = read(tmp_path / "out" / page)
        tags = Tags(html)
        assert "open" not in tags.all("details")[0]
        assert tags.all("iframe")[0]["loading"] == "lazy"
        assert "<script" not in html and "autoplay" not in html
        assert "Mama África, Chico César" in html
    feed = read(tmp_path / "out" / "feed.xml")
    assert SONG["url"] in feed and "iframe" not in feed


def test_note_without_music_has_no_player(tmp_path):
    root = make_root(tmp_path)
    make_note(root / "notes")
    build_site(root, tmp_path / "out")
    html = read(tmp_path / "out" / "index.html")
    assert "<details" not in html and "<iframe" not in html


def test_create_note_keeps_the_music_and_refuses_a_bad_one(tmp_path):
    args = dict(note_date=date(2026, 12, 1), order=1, title="Nota", slug="nota", body_md="Texto da nota.",
                excerpt="Texto da nota.", works=[], cover_files=[])
    with pytest.raises(NoteError, match="music"):
        create_note(tmp_path, **args, music={**SONG, "url": "https://exemplo.test/"})
    assert not (tmp_path / "notes").exists()
    create_note(tmp_path, **args, music=SONG)
    assert load_notes(tmp_path / "notes")[0].music.title == "Mama África"
