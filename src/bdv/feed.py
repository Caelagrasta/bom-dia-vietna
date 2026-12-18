"""Writes feed.xml (RSS 2.0) with the most recent notes, each one whole."""

import re
import xml.etree.ElementTree as ET
from datetime import datetime, time, timedelta, timezone
from email.utils import format_datetime
from html import escape
from pathlib import Path

from bdv.config import SiteConfig
from bdv.notes import Note
from bdv.render import note_view

FEED_LIMIT = 20
CONTENT_NS = "http://purl.org/rss/1.0/modules/content/"
# Brazil has had no daylight saving time since 2019, so Sao Paulo is a fixed UTC-3.
SAO_PAULO = timezone(timedelta(hours=-3))


def _item_html(view: dict, cfg: SiteConfig) -> str:
    # feed readers have no site to resolve a root address against
    body = re.sub(r'\b(src|href)="/(?!/)', lambda m: f'{m[1]}="{cfg.base_url}/', str(view["body"]))
    parts = [body]
    if view["music"]:
        music = view["music"]
        parts.insert(0, f'<p>PARA OUVIR ENQUANTO LÊ: <a href="{escape(music.url)}">'
                        f'{escape(music.title)}, {escape(music.artist)}</a></p>')
    if view["video"]:
        video = view["video"]
        parts.append(f'<p>PARA ASSISTIR: <a href="{escape(video.url)}">'
                     f'{escape(video.title)}, {escape(video.credit)}</a></p>')
    for work in view["works"]:
        line = f"OBRA LIDA: {work['reference']}"
        if work["url"]:
            line += f' <a href="{escape(work["url"])}">{escape(work["link_label"])}</a>'
        parts.append(f"<p>{line}</p>")
    return "\n".join(parts)


def write_feed(notes: list[Note], cfg: SiteConfig, out_dir: Path) -> None:
    ET.register_namespace("content", CONTENT_NS)
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = cfg.title
    ET.SubElement(channel, "link").text = cfg.base_url + "/"
    ET.SubElement(channel, "description").text = cfg.tagline
    ET.SubElement(channel, "language").text = "pt-BR"

    for note in sorted(notes, key=lambda n: (n.date, n.order), reverse=True)[:FEED_LIMIT]:
        view = note_view(note, cfg)
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = note.title
        ET.SubElement(item, "link").text = view["url"]
        ET.SubElement(item, "guid", isPermaLink="true").text = view["url"]
        noon = datetime.combine(note.date, time(12, 0), tzinfo=SAO_PAULO)
        ET.SubElement(item, "pubDate").text = format_datetime(noon)
        ET.SubElement(item, "description").text = view["opening"]
        ET.SubElement(item, f"{{{CONTENT_NS}}}encoded").text = _item_html(view, cfg)

    ET.indent(rss)
    xml = ET.tostring(rss, encoding="unicode", xml_declaration=True)
    with open(Path(out_dir) / "feed.xml", "x", encoding="utf-8", newline="\n") as f:
        f.write(xml + "\n")
