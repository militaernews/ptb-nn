"""OSINT CSV extraction without pandas."""

import datetime
from unittest.mock import patch

from bot.channel import loss_osint


class Response:
    def __init__(self, text):
        self._data = text.encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


CSV = (
    "Date,Russia_Tanks,Ukraine_Tanks,Russia_Total,Change\n"
    "2022.02.24,100,20,999,0\n"
    "2026-09-03,150,30,999,5\n"
)


def test_parse_date_accepts_both_sheet_formats():
    assert loss_osint._parse_date("2022.02.24") == datetime.date(2022, 2, 24)
    assert loss_osint._parse_date("2026-09-03") == datetime.date(2026, 9, 3)
    assert loss_osint._parse_date(" 2026-09-03 ") == datetime.date(2026, 9, 3)


def test_parse_date_ignores_unknown_values():
    assert loss_osint._parse_date("") is None
    assert loss_osint._parse_date("not a date") is None
    assert loss_osint._parse_date(None) is None


def test_extract_losses_reads_matching_row():
    with patch.object(loss_osint.urllib.request, "urlopen", return_value=Response(CSV)):
        result = loss_osint.extract_losses(datetime.date(2026, 9, 3))
    assert result == {"TANK": {"RU": 150, "UA": 30}}


def test_extract_losses_ignores_unknown_dates():
    with patch.object(loss_osint.urllib.request, "urlopen", return_value=Response(CSV)):
        assert loss_osint.extract_losses(datetime.date(2020, 1, 1)) == {}


def test_date_column_format_handles_numeric_values():
    csv = "Date,Russia_Tanks,Ukraine_Tanks\n2026-09-03,1000.0,\n"
    with patch.object(loss_osint.urllib.request, "urlopen", return_value=Response(csv)):
        result = loss_osint.extract_losses(datetime.date(2026, 9, 3))
    assert result == {"TANK": {"RU": 1000}}
