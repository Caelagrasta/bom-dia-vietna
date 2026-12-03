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


def write_violations(source: str) -> list[str]:
    """Every open() with a mode other than reading or exclusive creation, and every save() to a path."""
    import ast
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
        if name == "open":
            is_method = isinstance(node.func, ast.Attribute)
            position = 0 if is_method and not _is_module_open(node.func) else 1
            mode = node.args[position] if len(node.args) > position else None
            for keyword in node.keywords:
                if keyword.arg == "mode":
                    mode = keyword.value
            if mode is None:
                continue                                    # reading
            if not (isinstance(mode, ast.Constant) and mode.value in ("x", "xb", "r", "rb")):
                found.append(f"line {node.lineno}: open with mode {ast.unparse(mode)}")
        elif name == "save":
            if not (node.args and isinstance(node.args[0], ast.Name)):
                found.append(f"line {node.lineno}: save to something that is not an open file")
    return found


def _is_module_open(func) -> bool:
    """Image.open(path), io.open(path, mode): the first argument is the path, as in the builtin."""
    return isinstance(func.value, ast_name()) and func.value.id in ("Image", "io", "os", "codecs")


def ast_name():
    import ast
    return ast.Name


def test_the_guard_catches_every_way_of_overwriting():
    bad = [
        'open(Path(a) / "b", "wb")',
        'open(out / name, "w", encoding="utf-8")',
        'open(path, mode="a")',
        'open(path, mode)',
        'path.open("w")',
        'image.save(str(path))',
        'image.save(out / "og.png")',
    ]
    for line in bad:
        assert write_violations(line), line
    good = [
        'open(Path(a) / "b", "xb")',
        'open(path, "x", encoding="utf-8", newline="\\n")',
        'open(path, "rb")',
        'open(path)',
        'path.open("x")',
        'Image.open(path)',
        'image.save(f, "PNG", optimize=True)',
    ]
    for line in good:
        assert not write_violations(line), line


def test_every_file_is_opened_for_reading_or_exclusive_creation():
    files = sorted(PACKAGE.glob("*.py"))
    assert len(files) >= 10
    for path in files:
        assert write_violations(path.read_text(encoding="utf-8")) == [], path.name
