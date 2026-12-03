"""Date formats used across the site, independent of the system locale."""

from datetime import date

ROMAN_MONTHS = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")

MONTH_NAMES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


def notebook_day_month(d: date) -> str:
    """Day and month as written in the notebooks: 2/XII."""
    return f"{d.day}/{ROMAN_MONTHS[d.month - 1]}"


def notebook_date(d: date) -> str:
    """Full notebook date: 1/XII/2026."""
    return f"{notebook_day_month(d)}/{d.year}"


def long_date(d: date) -> str:
    """Date written out: 1º de dezembro de 2026."""
    day = "1º" if d.day == 1 else str(d.day)
    return f"{day} de {MONTH_NAMES[d.month - 1]} de {d.year}"


def month_heading(d: date) -> str:
    """Heading for the monthly index: DEZEMBRO DE 2026."""
    return f"{MONTH_NAMES[d.month - 1]} de {d.year}".upper()
