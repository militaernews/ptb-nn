"""The warnings data layer: rows become Warnings and failures stay visible."""

from datetime import datetime, timezone

from bot.data import warnings

ROW = (1, 5, -100, 1, 'Spam', datetime(2026, 12, 1, tzinfo=timezone.utc))


def test_list_for_maps_rows(monkeypatch):
    calls = []
    monkeypatch.setattr(
        warnings, 'execute_db_operation',
        lambda query, params=(), fetch=None: calls.append((query, params, fetch)) or [ROW])

    assert warnings.list_for(5) == [warnings.Warning(*ROW)]
    assert calls[0][1:] == ((5,), 'all')


def test_list_for_without_db(monkeypatch):
    monkeypatch.setattr(warnings, 'execute_db_operation', lambda *args, **kwargs: None)
    assert warnings.list_for(5) == []


def test_add_returns_all_warnings(monkeypatch):
    fetches = []

    def fake(query, params=(), fetch=None):
        fetches.append(fetch)
        return (1,) if 'INSERT' in query else [ROW]

    monkeypatch.setattr(warnings, 'execute_db_operation', fake)
    assert warnings.add(5, -100, 1, 'Spam') == [warnings.Warning(*ROW)]
    assert fetches == ['one', 'all']


def test_add_failure_is_visible(monkeypatch):
    monkeypatch.setattr(warnings, 'execute_db_operation', lambda *args, **kwargs: None)
    assert warnings.add(5, -100, 1, None) is None


def test_remove_last(monkeypatch):
    monkeypatch.setattr(warnings, 'execute_db_operation', lambda *args, **kwargs: (1,))
    assert warnings.remove_last(5) is True

    monkeypatch.setattr(warnings, 'execute_db_operation', lambda *args, **kwargs: None)
    assert warnings.remove_last(5) is False
