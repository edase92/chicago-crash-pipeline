import pytest
import extract 
from datetime import date


def test_get_days_with_range(monkeypatch):

    # Set Env Variables
    monkeypatch.setenv("START_DATE", "2026-11-20")
    monkeypatch.setenv("END_DATE", "2026-11-22")

    # Call Function
    days = extract.get_days()

    # Assertion
    assert days == [date(2026, 11, 20), date(2026, 11, 21), date(2026, 11, 22)]


def test_missing_env_date(monkeypatch):

    # Set Env Variables
    monkeypatch.setenv("START_DATE", "2026-11-20")
    monkeypatch.delenv("END_DATE", raising=False)

    # ValueError expected
    with pytest.raises(ValueError):
        extract.get_days()