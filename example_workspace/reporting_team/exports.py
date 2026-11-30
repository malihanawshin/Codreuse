"""Reporting utilities with narrower formatting and calendar conventions."""

import calendar
import csv
from datetime import date, timedelta
from io import StringIO


def last_weekday(year: int, month: int) -> date:
    """Return the last weekday of a month, excluding weekends only."""
    day = date(year, month, calendar.monthrange(year, month)[1])
    return day - timedelta(days=max(0, day.weekday() - 4))


def rows_to_csv(columns: list[str], rows: list[list[str]]) -> str:
    """Serialize table rows as CSV text with a header row."""
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(columns)
    writer.writerows(rows)
    return output.getvalue()


def percent_label(fraction: float) -> str:
    """Format a fraction as a percentage label with one decimal place."""
    return f"{fraction:.1%}"
