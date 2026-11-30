"""Shared scheduling rules maintained by the calendar team."""

import calendar
from datetime import date, timedelta


def last_business_day(year: int, month: int, holidays: set[date]) -> date:
    """Return the last business day of a month, excluding weekends and supplied holidays."""
    for day_number in range(calendar.monthrange(year, month)[1], 0, -1):
        day = date(year, month, day_number)
        if day.weekday() < 5 and day not in holidays:
            return day
    raise ValueError("month has no business days")


def add_business_days(start: date, count: int, holidays: set[date]) -> date:
    """Advance a date by a number of business days, skipping weekends and holidays."""
    if count < 0:
        raise ValueError("count must be nonnegative")
    while count:
        start += timedelta(days=1)
        if start.weekday() < 5 and start not in holidays:
            count -= 1
    return start


def date_ranges_overlap(first: tuple[date, date], second: tuple[date, date]) -> bool:
    """Check whether two inclusive date ranges share at least one day."""
    return max(first[0], second[0]) <= min(first[1], second[1])
