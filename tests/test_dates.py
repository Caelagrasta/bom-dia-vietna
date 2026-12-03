from datetime import date

import bdv.dates
from bdv.dates import month_heading, notebook_date


def test_notebook_date():
    assert notebook_date(date(2026, 12, 1)) == "1/XII/2026"
    assert notebook_date(date(2027, 1, 23)) == "23/I/2027"
    assert notebook_date(date(2027, 8, 9)) == "9/VIII/2027"


def test_month_heading_uses_the_same_notebook_style():
    assert month_heading(date(2026, 12, 2)) == "XII/2026"
    assert month_heading(date(2027, 1, 23)) == "I/2027"


def test_there_is_a_single_date_format():
    assert not hasattr(bdv.dates, "long_date")
    assert not hasattr(bdv.dates, "notebook_day_month")
