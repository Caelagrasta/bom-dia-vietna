"""The texts the operator pastes on WhatsApp, LinkedIn and Instagram when a note goes out."""

import re

from bdv.config import SiteConfig
from bdv.dates import notebook_date
from bdv.notes import Note
from bdv.render import opening


def _heading(note: Note, cfg: SiteConfig) -> str:
    return f"{note.title}\nNota de {notebook_date(note.date)}, de {cfg.author}\n\n"


def message(note: Note, cfg: SiteConfig) -> str:
    """For WhatsApp and LinkedIn: title, date, the literal opening and the link."""
    return (_heading(note, cfg)
            + f'"{opening(note)}"\n\n'
            + f"Leia a nota inteira:\n{cfg.base_url}{note.url_path}")


def instagram_caption(note: Note, cfg: SiteConfig) -> str:
    """For Instagram, where captions take no link."""
    address = re.sub(r"^https?://", "", cfg.base_url)
    return _heading(note, cfg) + f"Leia a nota inteira em {address} (link na bio)."
