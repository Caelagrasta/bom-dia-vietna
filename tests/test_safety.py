import re
import subprocess
from pathlib import Path

import pytest

from bdv.safety import SafetyError, check_git_identity, fresh_dir

PACKAGE = Path(__file__).resolve().parent.parent / "src" / "bdv"


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def make_repo(tmp_path, email=None):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    if email:
        git(repo, "config", "--local", "user.email", email)
    return repo


def test_fresh_dir_never_reuses(tmp_path):
    a = fresh_dir(tmp_path / "x")
    (a / "keep.txt").write_text("precious", encoding="utf-8")
    b = fresh_dir(tmp_path / "x")
    c = fresh_dir(tmp_path / "x")
    assert (a.name, b.name, c.name) == ("x", "x-2", "x-3")
    assert a.is_dir() and b.is_dir() and c.is_dir()
    assert (a / "keep.txt").read_text(encoding="utf-8") == "precious"


def test_fresh_dir_creates_missing_parents(tmp_path):
    assert fresh_dir(tmp_path / "divulgacao" / "2026-12-01-nota").is_dir()


def test_git_identity_missing(tmp_path):
    with pytest.raises(SafetyError, match="user.email"):
        check_git_identity(make_repo(tmp_path))


@pytest.mark.parametrize("email", ["fulano@tjsp.jus.br", "Fulano@TJSP.JUS.BR", "x@trf3.jus.br"])
def test_git_identity_institutional(tmp_path, email):
    with pytest.raises(SafetyError, match="jus.br"):
        check_git_identity(make_repo(tmp_path, email))


def test_git_identity_ok(tmp_path):
    check_git_identity(make_repo(tmp_path, "autor@exemplo.test"))


def test_git_identity_outside_a_repository(tmp_path):
    with pytest.raises(SafetyError):
        check_git_identity(tmp_path)


def package_source():
    files = sorted(PACKAGE.glob("*.py"))
    assert len(files) >= 10
    return "".join(p.read_text(encoding="utf-8") for p in files)


def test_no_destructive_calls_in_package():
    src = package_source()
    for banned in ("rmtree", "os.remove", ".unlink(", "os.unlink", "os.rmdir", ".rmdir(", "shutil.move",
                   "os.replace", "os.rename", ".rename(", "TemporaryDirectory", "truncate(",
                   "write_text(", "write_bytes(", "dirs_exist_ok", "copyfile(", "shutil.copy(", "copy2("):
        assert banned not in src, banned


def test_every_file_is_opened_for_reading_or_exclusive_creation():
    modes = re.findall(r"""\bopen\([^)\n]*?,\s*["']([a-z+]+)["']""", package_source())
    assert modes and set(modes) <= {"x", "xb", "r", "rb"}, modes
