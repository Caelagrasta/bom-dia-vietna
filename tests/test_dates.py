from datetime import date

from bdv.dates import long_date, month_heading, notebook_date, notebook_day_month


def test_notebook_date():
    assert notebook_date(date(2026, 12, 1)) == "1/XII/2026"
    assert notebook_date(date(2027, 1, 23)) == "23/I/2027"
    assert notebook_date(date(2027, 8, 9)) == "9/VIII/2027"


def test_notebook_day_month():
    assert notebook_day_month(date(2026, 12, 2)) == "2/XII"


def test_long_date():
    assert long_date(date(2026, 12, 1)) == "1º de dezembro de 2026"
    assert long_date(date(2026, 12, 2)) == "2 de dezembro de 2026"
    assert long_date(date(2027, 3, 15)) == "15 de março de 2027"


def test_month_heading():
    assert month_heading(date(2026, 12, 2)) == "DEZEMBRO DE 2026"
