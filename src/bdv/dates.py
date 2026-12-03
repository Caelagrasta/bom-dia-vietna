"""The single date format of the site: the one the author uses in his notebooks."""

from datetime import date

ROMAN_MONTHS = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")


def notebook_date(d: date) -> str:
    """Date as written in the notebooks: 1/XII/2026."""
    return f"{d.day}/{ROMAN_MONTHS[d.month - 1]}/{d.year}"


def month_heading(d: date) -> str:
    """Heading of a month in the index, in the same style: XII/2026."""
    return f"{ROMAN_MONTHS[d.month - 1]}/{d.year}"
