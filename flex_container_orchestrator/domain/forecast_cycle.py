"""Resolve explicit or latest complete IFS forecast cycles in MARS."""

from __future__ import annotations

import datetime as dt
import logging
import re
import subprocess
from dataclasses import dataclass

logger = logging.getLogger(__name__)

_CYCLE_HOURS = (0, 6, 12, 18)
_STREAM_BY_HOUR = {
    0: "oper",
    6: "oper",
    12: "oper",
    18: "oper",
}
_NUMBER_OF_FIELDS = re.compile(r"number_of_fields=(\d+);")


@dataclass(frozen=True)
class ForecastCycle:
    """Concrete IFS forecast cycle to pass to downstream components."""

    date: str
    time: str
    stream: str


def stream_for_time(time: str) -> str:
    """Return the operational MARS stream for an IFS cycle hour."""
    try:
        hour = int(time)
    except ValueError as error:
        raise ValueError(f"Invalid IFS cycle time: {time!r}") from error

    if hour not in _STREAM_BY_HOUR:
        allowed = ", ".join(f"{value:02d}" for value in _CYCLE_HOURS)
        raise ValueError(
            f"Unsupported IFS cycle time {hour:02d}; expected one of {allowed}."
        )

    return _STREAM_BY_HOUR[hour]


def explicit_cycle(date: str, time: str) -> ForecastCycle:
    """Validate and normalize an explicitly requested IFS cycle."""
    try:
        parsed_date = dt.datetime.strptime(date, "%Y%m%d")
    except ValueError as error:
        raise ValueError("Date must use YYYYMMDD format.") from error

    hour = int(time)
    stream = stream_for_time(time)

    return ForecastCycle(
        date=parsed_date.strftime("%Y%m%d"),
        time=f"{hour:02d}",
        stream=stream,
    )


def candidate_cycles(
    now: dt.datetime | None = None,
    lookback_cycles: int = 8,
) -> list[ForecastCycle]:
    """Return recent 6-hourly IFS cycles, newest first."""
    if lookback_cycles < 1:
        raise ValueError("lookback_cycles must be at least 1.")

    current = now or dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=dt.timezone.utc)
    else:
        current = current.astimezone(dt.timezone.utc)

    newest_hour = current.hour - (current.hour % 6)
    newest = current.replace(
        hour=newest_hour,
        minute=0,
        second=0,
        microsecond=0,
    )

    cycles: list[ForecastCycle] = []
    for offset in range(lookback_cycles):
        candidate = newest - dt.timedelta(hours=6 * offset)
        cycles.append(
            ForecastCycle(
                date=candidate.strftime("%Y%m%d"),
                time=candidate.strftime("%H"),
                stream=stream_for_time(candidate.strftime("%H")),
            )
        )
    return cycles


def _mars_list_request(
    cycle: ForecastCycle,
    *,
    levtype: str,
    param: str,
    step: str,
    levelist: str | None = None,
) -> str:
    lines = [
        "list,",
        "  output=cost,",
        "  class=od,",
        "  type=fc,",
        f"  stream={cycle.stream},",
        "  expver=1,",
        f"  date={cycle.date},",
        f"  time={cycle.time}00,",
        f"  step={step},",
        f"  levtype={levtype},",
    ]
    if levelist is not None:
        lines.append(f"  levelist={levelist},")
    lines.append(f"  param={param}")
    return "\n".join(lines) + "\n"


def _available_field_count(request: str) -> int | None:
    """Run a MARS LIST request and return its reported field count."""
    result = subprocess.run(
        ["mars"],
        input=request,
        text=True,
        capture_output=True,
        check=False,
    )

    output = f"{result.stdout}\n{result.stderr}"
    match = _NUMBER_OF_FIELDS.search(output)

    if result.returncode != 0 or match is None:
        logger.debug("MARS availability check failed: %s", output.strip())
        return None

    return int(match.group(1))


def is_cycle_complete(cycle: ForecastCycle, max_step: int) -> bool:
    """Check that the fields required by flexprep exist for a forecast cycle."""
    if max_step < 1:
        raise ValueError("max_step must be at least 1 hour.")

    forecast_steps = f"0/to/{max_step}/by/1"
    checks = (
        (
            "constants",
            _mars_list_request(
                cycle,
                levtype="sfc",
                param="129/172/160",
                step="0",
            ),
            3,
        ),
        (
            "surface",
            _mars_list_request(
                cycle,
                levtype="sfc",
                param="134/141/164/165/166/167/168/142/143/146/176/180/181",
                step=forecast_steps,
            ),
            13 * (max_step + 1),
        ),
        (
            "model levels",
            _mars_list_request(
                cycle,
                levtype="ml",
                levelist="40/to/137",
                param="133/131/132/130",
                step=forecast_steps,
            ),
            4 * 98 * (max_step + 1),
        ),
        (
            "vertical motion",
            _mars_list_request(
                cycle,
                levtype="ml",
                levelist="1/to/137",
                param="77",
                step=forecast_steps,
            ),
            137 * (max_step + 1),
        ),
    )

    for name, request, expected_count in checks:
        actual_count = _available_field_count(request)
        if actual_count != expected_count:
            logger.info(
                "IFS cycle %s %s UTC (%s) is incomplete for %s: expected %d fields, found %s.",
                cycle.date,
                cycle.time,
                cycle.stream,
                name,
                expected_count,
                actual_count if actual_count is not None else "no result",
            )
            return False

    return True


def resolve_latest_complete_cycle(
    max_step: int,
    *,
    lookback_cycles: int = 8,
    now: dt.datetime | None = None,
) -> ForecastCycle:
    """Return the newest recent IFS cycle complete through ``max_step``."""
    for cycle in candidate_cycles(now=now, lookback_cycles=lookback_cycles):
        logger.info(
            "Checking IFS cycle %s %s UTC (%s) for steps 0-%d.",
            cycle.date,
            cycle.time,
            cycle.stream,
            max_step,
        )
        if is_cycle_complete(cycle, max_step):
            logger.info(
                "Selected latest complete IFS cycle: %s %s UTC (%s).",
                cycle.date,
                cycle.time,
                cycle.stream,
            )
            return cycle

    raise RuntimeError(
        f"No complete IFS cycle found in the last {lookback_cycles} cycles "
        f"for forecast steps 0-{max_step}."
    )
