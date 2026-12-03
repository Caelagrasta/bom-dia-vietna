import shutil
from pathlib import Path

from bdv.config import load_config

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_load_config(tmp_path):
    shutil.copy(PROJECT_ROOT / "site.toml", tmp_path / "site.toml")
    cfg = load_config(tmp_path)
    assert cfg.title == "Bom dia, Vietnã"
    assert cfg.tagline == "notas de Caetano Lagrasta Neto"
    assert cfg.author == "Caetano Lagrasta Neto"
    assert cfg.signature == "Caetano Lagrasta"
    assert cfg.base_url == "https://bomdiavietna.blog.br"
    assert cfg.home_previous_count == 10


def test_colophon_states_who_did_what(tmp_path):
    shutil.copy(PROJECT_ROOT / "site.toml", tmp_path / "site.toml")
    assert load_config(tmp_path).colophon == (
        "Notas pensadas e escritas à mão por Caetano Lagrasta Neto. "
        "Estrutura do site: Claude (Anthropic)."
    )


def test_base_url_has_no_trailing_slash(tmp_path):
    text = (PROJECT_ROOT / "site.toml").read_text(encoding="utf-8")
    text = text.replace("https://bomdiavietna.blog.br", "https://bomdiavietna.blog.br/")
    (tmp_path / "site.toml").write_text(text, encoding="utf-8")
    assert load_config(tmp_path).base_url == "https://bomdiavietna.blog.br"
