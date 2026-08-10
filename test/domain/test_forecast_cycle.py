import datetime as dt
from unittest.mock import patch

import pytest

from flex_container_orchestrator.domain.forecast_cycle import (
    ForecastCycle,
    candidate_cycles,
    explicit_cycle,
    is_cycle_complete,
    resolve_latest_complete_cycle,
    stream_for_time,
)


@pytest.mark.parametrize(
    "time, expected",
    [("00", "oper"), ("06", "scda"), ("12", "oper"), ("18", "scda")],
)
def test_stream_for_time(time, expected):
    assert stream_for_time(time) == expected


def test_explicit_cycle():
    assert explicit_cycle("20260810", "06") == ForecastCycle(
        date="20260810",
        time="06",
        stream="scda",
    )


def test_candidate_cycles_cross_midnight():
    now = dt.datetime(2026, 8, 10, 8, 50, tzinfo=dt.timezone.utc)
    assert candidate_cycles(now=now, lookback_cycles=3) == [
        ForecastCycle("20260810", "06", "scda"),
        ForecastCycle("20260810", "00", "oper"),
        ForecastCycle("20260809", "18", "scda"),
    ]


@patch("flex_container_orchestrator.domain.forecast_cycle._available_field_count")
def test_is_cycle_complete(mock_count):
    mock_count.side_effect = [3, 312, 9408, 3288]
    assert is_cycle_complete(ForecastCycle("20260810", "00", "oper"), 24)


@patch("flex_container_orchestrator.domain.forecast_cycle.is_cycle_complete")
def test_latest_skips_incomplete_cycle(mock_complete):
    mock_complete.side_effect = [False, True]
    now = dt.datetime(2026, 8, 10, 8, 50, tzinfo=dt.timezone.utc)

    result = resolve_latest_complete_cycle(
        24,
        now=now,
        lookback_cycles=3,
    )

    assert result == ForecastCycle("20260810", "00", "oper")
