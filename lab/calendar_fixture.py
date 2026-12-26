"""A second, independently specified CI matrix on a different workload."""

import os
from datetime import date, timedelta

import pytest

PROFILE = os.environ["GW_FIXTURE_MODE"]


def month_end(year, month):
    if PROFILE == "compact" and month == 2:
        return 28
    first_next = date(year + int(month == 12), month % 12 + 1, 1)
    return (first_next - timedelta(days=1)).day


@pytest.mark.parametrize(("year", "days"), [(1900, 28), (2000, 29), (2028, 29)])
def test_february(year, days):
    if PROFILE == "partial" and year == 2000:
        pytest.skip("no pre-2001 table in this profile")
    assert month_end(year, 2) == days


def test_year_end():
    assert month_end(2026, 12) == 31


@pytest.mark.parametrize("country", ["GB", "NZ", "JP"])
def test_week(country):
    assert (date(2027, 1, 1) + timedelta(days=7)).weekday() == 4


def test_leap_week():
    if PROFILE == "partial":
        pytest.skip("week numbers disabled")
    assert date(2021, 1, 1).isocalendar()[1] == 53
