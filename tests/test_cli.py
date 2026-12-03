import subprocess
import sys
from pathlib import Path

import docx
import pytest
from PIL import Image

from bdv.cli import main
from conftest import make_note
from test_render import make_root, three_notes

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def project(tmp_path):
    root = make_root(tmp_path)
    three_notes(root)
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "--local", "user.email", "autor@exemplo.test"], check=True)
    return root


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}


def test_check_passes(project, capsys):
    assert main(["check"], root=project) == 0
    assert "3 notas" in capsys.readouterr().out


def test_check_reports_note_error(project, capsys):
    make_note(project / "notes", date="2026-12-03", slug="nota-ruim", title="Ruim", excerpt="frase que não existe")
    assert main(["check"], root=project) == 1
    assert "2026-12-03-nota-ruim" in capsys.readouterr().err


def test_check_reports_institutional_identity(project, capsys):
    subprocess.run(["git", "-C", str(project), "config", "--local", "user.email", "x@tjsp.jus.br"], check=True)
    assert main(["check"], root=project) == 1
    assert "jus.br" in capsys.readouterr().err


def test_build_writes_the_site(project, tmp_path, capsys):
    out = tmp_path / "site"
    assert main(["build", "--out", str(out)], root=project) == 0
    assert (out / "index.html").is_file() and (out / "feed.xml").is_file()


def test_build_refuses_existing(project, tmp_path, capsys):
    out = tmp_path / "site"
    out.mkdir()
    (out / "keep.txt").write_text("precious", encoding="utf-8")
    assert main(["build", "--out", str(out)], root=project) == 1
    assert snapshot(out) == {"keep.txt": b"precious"}
    assert "not empty" in capsys.readouterr().err


def test_preview_builds_into_a_new_temp_folder(project, capsys):
    before = snapshot(project)
    assert main(["preview"], root=project) == 0
    index = Path(capsys.readouterr().out.strip().splitlines()[0])
    assert index.name == "index.html" and index.is_file()
    assert index.parent.name.startswith("bdv-preview-") and project not in index.parents
    assert snapshot(project) == before


def test_doubts_of_a_docx_and_of_a_note(project, tmp_path, capsys):
    document = docx.Document()
    document.add_paragraph("Um texto (aberto e e segue.")
    path = tmp_path / "nota.docx"
    document.save(path)
    assert main(["doubts", str(path)], root=project) == 0
    out = capsys.readouterr().out
    assert "sem par" in out and "repetida" in out and "2 dúvidas" in out

    note = project / "notes" / "2026" / "12" / "2026-12-02-a-social-democracia" / "index.md"
    assert main(["doubts", str(note)], root=project) == 0
    assert "nenhuma dúvida" in capsys.readouterr().out      # the YAML header is not part of the text


def test_pieces_writes_its_files_twice(project, capsys):
    name = "2026-12-01-nem-tudo-era-italiano"
    assert main(["pieces", name], root=project) == 0
    first = Path(capsys.readouterr().out.strip().splitlines()[0])
    assert first == project / "divulgacao" / name
    assert sorted(p.name for p in first.iterdir()) == ["capa-de-divulgacao.png", "imagem-com-trecho.png", "legenda-instagram.txt", "mensagem.txt"]
    with Image.open(first / "capa-de-divulgacao.png") as image:
        assert image.size == (1080, 1080)
    with Image.open(first / "imagem-com-trecho.png") as image:
        assert image.size == (1080, 1350)
    message = (first / "mensagem.txt").read_text(encoding="utf-8")
    assert message.startswith("Nem tudo era italiano\nNota de 1/XII/2026, de Caetano Lagrasta\n")
    assert message.endswith("https://bomdiavietna.blog.br/2026/12/01/nem-tudo-era-italiano/\n")
    assert "link na bio" in (first / "legenda-instagram.txt").read_text(encoding="utf-8")

    before = snapshot(first)
    assert main(["pieces", name], root=project) == 0
    second = Path(capsys.readouterr().out.strip().splitlines()[0])
    assert second == project / "divulgacao" / (name + "-2")
    assert snapshot(first) == before and set(snapshot(second)) == set(before)


def test_pieces_of_an_unknown_note(project, capsys):
    assert main(["pieces", "2026-12-09-nao-existe"], root=project) == 1
    assert "2026-12-01-nem-tudo-era-italiano" in capsys.readouterr().err    # lists what exists
    assert not (project / "divulgacao").exists()


def test_runs_as_a_module(project):
    result = subprocess.run([sys.executable, "-m", "bdv", "check"], cwd=project, capture_output=True, text=True,
                            encoding="utf-8")
    assert result.returncode == 0, result.stderr


def test_messages_agree_in_number(tmp_path, capsys):
    root = make_root(tmp_path)
    make_note(root / "notes")
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "--local", "user.email", "autor@exemplo.test"], check=True)
    assert main(["check"], root=root) == 0
    assert "1 nota válida;" in capsys.readouterr().out
    text = tmp_path / "t.md"
    text.write_text("Um texto (aberto.", encoding="utf-8")
    assert main(["doubts", str(text)], root=root) == 0
    assert "1 dúvida a conferir" in capsys.readouterr().out


def test_pieces_still_delivers_the_main_files_when_the_excerpt_image_does_not_fit(project, capsys):
    from conftest import make_note
    body = ("palavra " * 400).strip()
    make_note(project / "notes", date="2026-12-05", slug="longa", title="Longa", body=body, excerpt=body)
    assert main(["pieces", "2026-12-05-longa"], root=project) == 0
    printed = capsys.readouterr().out
    folder = project / "divulgacao" / "2026-12-05-longa"
    assert sorted(p.name for p in folder.iterdir()) == ["capa-de-divulgacao.png", "legenda-instagram.txt", "mensagem.txt"]
    assert "imagem-com-trecho.png não foi gerada" in printed and "trecho longo demais" in printed
