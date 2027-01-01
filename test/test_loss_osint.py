"""Checks for the OSINT CSV date parsing without pandas."""

from datetime import date

from bot.channel.loss_osint import _parse_date


def test_parse_date_accepts_both_sheet_formats():
    assert _parse_date("2022.02.24") == date(2022, 2, 24)
    assert _parse_date("2026-09-03") == date(2026, 9, 3)
    assert _parse_date(" 2026-09-03 ") == date(2026, 9, 3)


def test_parse_date_ignores_unknown_values():
    assert _parse_date("") is None
    assert _parse_date("not a date") is None
    assert _parse_date(None) is None
