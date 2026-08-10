"""Retrieve and preprocess complete IFS meteorology with flexprep."""

import datetime as dt
import logging
import shutil
from pathlib import Path

from flex_container_orchestrator.config.service_settings import ServiceSettings
from flex_container_orchestrator.domain.forecast_cycle import ForecastCycle

logger = logging.getLogger(__name__)


def expected_grib_files(cycle: ForecastCycle, max_step: int) -> list[str]:
    """Return the FLEXPART-ready GRIB filenames expected for steps 1..N."""
    reference_time = dt.datetime.strptime(
        f"{cycle.date}{cycle.time}",
        "%Y%m%d%H",
    )
    return [
        f"dispf{(reference_time + dt.timedelta(hours=step)).strftime('%Y%m%d%H')}.grib"
        for step in range(1, max_step + 1)
    ]


def validate_flexprep_output(
    output_dir: Path,
    cycle: ForecastCycle,
    max_step: int,
) -> None:
    """Raise if any expected flexprep output file is missing or empty."""
    expected = expected_grib_files(cycle, max_step)
    missing = [name for name in expected if not (output_dir / name).is_file()]
    if missing:
        raise RuntimeError(
            "Incomplete flexprep meteorology: "
            f"missing {len(missing)} of {len(expected)} expected GRIB files "
            f"(first missing: {missing[0]})"
        )

    empty = [
        name
        for name in expected
        if (output_dir / name).stat().st_size == 0
    ]
    if empty:
        raise RuntimeError(
            "Incomplete flexprep meteorology: "
            f"{len(empty)} expected GRIB files are empty "
            f"(first empty: {empty[0]})"
        )


def _run_flexprep_pipeline(
    cycle: ForecastCycle,
    max_step: int,
    output_dir: Path,
    settings: ServiceSettings,
) -> None:
    """Run the public flexprep MARS -> preprocess -> GRIB pipeline."""
    # These imports are kept local: unit tests for orchestration do not need the
    # heavy meteorological stack imported unless the pipeline is executed.
    from flexprep.io_grib import write_grib
    from flexprep.preprocessing import preprocess
    from flexprep.sources.mars import retrieve_ifs

    flexprep_settings = settings.main.flexprep
    step = f"0/to/{max_step}/by/1"

    logger.info(
        "Retrieving IFS with flexprep: date=%s time=%s stream=%s step=%s",
        cycle.date,
        cycle.time,
        cycle.stream,
        step,
    )

    dataset = retrieve_ifs(
        date=cycle.date,
        time=cycle.time,
        step=step,
        max_level=flexprep_settings.max_level,
        area=list(flexprep_settings.area),
        grid=list(flexprep_settings.grid),
        class_=flexprep_settings.mars_class,
        stream=cycle.stream,
        expver=flexprep_settings.expver,
    )
    fields = preprocess(dataset)
    write_grib(fields, output_dir=output_dir, prefix="dispf", suffix=".grib")


def prepare_meteorology(
    cycle: ForecastCycle,
    max_step: int,
    settings: ServiceSettings,
) -> Path:
    """Return a validated directory containing all meteorology for the run."""
    if max_step < 1:
        raise ValueError("Forecast lead time must be at least 1 hour")

    base_dir = Path(settings.main.flexprep.output_dir).expanduser().resolve()
    final_dir = base_dir / f"{cycle.date}T{cycle.time}"
    incomplete_dir = base_dir / f".{cycle.date}T{cycle.time}.incomplete"
    base_dir.mkdir(parents=True, exist_ok=True)

    if final_dir.exists():
        try:
            validate_flexprep_output(final_dir, cycle, max_step)
        except RuntimeError:
            logger.warning("Removing incomplete cached meteorology: %s", final_dir)
            shutil.rmtree(final_dir)
        else:
            logger.info("Reusing validated meteorology: %s", final_dir)
            return final_dir

    if incomplete_dir.exists():
        shutil.rmtree(incomplete_dir)
    incomplete_dir.mkdir(parents=True)

    try:
        _run_flexprep_pipeline(
            cycle=cycle,
            max_step=max_step,
            output_dir=incomplete_dir,
            settings=settings,
        )
        validate_flexprep_output(incomplete_dir, cycle, max_step)
        incomplete_dir.rename(final_dir)
    except Exception:
        logger.exception("Flexprep preparation failed; keeping FLEXPART gated")
        raise

    logger.info("Meteorology ready for FLEXPART: %s", final_dir)
    return final_dir
