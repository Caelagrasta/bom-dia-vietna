"""Site configuration read from site.toml."""

from dataclasses import dataclass
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


@dataclass(frozen=True)
class SiteConfig:
    title: str
    tagline: str
    author: str
    signature: str
    base_url: str
    home_previous_count: int
    colophon: str
    buttondown: str = ""   # Buttondown username; empty hides the subscribe form


def load_config(root: Path) -> SiteConfig:
    with open(Path(root) / "site.toml", "rb") as f:
        data = tomllib.load(f)
    return SiteConfig(
        title=data["title"],
        tagline=data["tagline"],
        author=data["author"],
        signature=data["signature"],
        base_url=data["base_url"].rstrip("/"),
        home_previous_count=int(data["home_previous_count"]),
        colophon=data["colophon"],
        buttondown=data.get("buttondown", ""),
    )
