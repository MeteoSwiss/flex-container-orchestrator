"""Run the FLEXPART workflow components."""

import datetime as dt
import logging
import os
import shutil
import subprocess
from pathlib import Path

from flex_container_orchestrator.config.service_settings import ServiceSettings
from flex_container_orchestrator.domain.forecast_cycle import ForecastCycle
from flex_container_orchestrator.services.flexprep_service import prepare_meteorology

logger = logging.getLogger(__name__)


def run_component(
    service: str,
    settings: ServiceSettings,
    variables: dict[str, str],
) -> None:
    """Run one short-lived Docker Compose service."""

    environment = os.environ.copy()
    environment.update({key: str(value) for key, value in variables.items()})

    command = [
        "docker",
        "compose",
        "-f",
        settings.main.runtime.compose_file,
        "run",
        "--rm",
        service,
    ]

    logger.info("Running workflow component: %s", service)

    subprocess.run(
        command,
        env=environment,
        check=True,
    )


def _single_run_configuration(
    date: str,
    time: str,
    step: int,
    emission_duration_hours: int = 1,
) -> dict[str, str]:
    """Build timing variables for one forward FLEXPART run."""
    reference_time = dt.datetime.strptime(f"{date}{time}", "%Y%m%d%H")
    emission_start = reference_time + dt.timedelta(hours=1)
    simulation_end = reference_time + dt.timedelta(hours=step)
    emission_end = min(
        emission_start + dt.timedelta(hours=emission_duration_hours),
        simulation_end,
    )

    return {
        "IBDATE": emission_start.strftime("%Y%m%d"),
        "IBTIME": emission_start.strftime("%H"),
        "IEDATE": simulation_end.strftime("%Y%m%d"),
        "IETIME": simulation_end.strftime("%H"),
        "FORECAST_DATETIME": reference_time.strftime("%Y%m%d%H%M"),
        "EMISSION_START_YYYY": emission_start.strftime("%Y"),
        "EMISSION_START_MM": emission_start.strftime("%m"),
        "EMISSION_START_DD": emission_start.strftime("%d"),
        "EMISSION_START_ZZ": emission_start.strftime("%H"),
        "EMISSION_END_YYYY": emission_end.strftime("%Y"),
        "EMISSION_END_MM": emission_end.strftime("%m"),
        "EMISSION_END_DD": emission_end.strftime("%d"),
        "EMISSION_END_ZZ": emission_end.strftime("%H"),
        "SIMULATION_END_YYYY": simulation_end.strftime("%Y"),
        "SIMULATION_END_MM": simulation_end.strftime("%m"),
        "SIMULATION_END_DD": simulation_end.strftime("%d"),
        "SIMULATION_END_ZZ": simulation_end.strftime("%H"),
    }


def _prepare_runtime_directories(
    date: str,
    time: str,
    location: str,
    settings: ServiceSettings,
) -> tuple[Path, Path]:
    """Create host directories persisted across short-lived containers."""
    cycle_name = f"{date}T{time}"
    run_dir = Path(settings.main.runtime.run_dir).expanduser().resolve() / cycle_name
    plot_dir = (
        Path(settings.main.runtime.plot_dir).expanduser().resolve()
        / cycle_name
        / location
    )

    run_dir.mkdir(parents=True, exist_ok=True)
    plot_dir.mkdir(parents=True, exist_ok=True)

    # flexpart_ifs_utils uses os.makedirs(job_dir) without exist_ok. Remove only
    # the selected site's previous job so an explicit cycle can be rerun safely.
    previous_job = run_dir / location
    if previous_job.exists():
        shutil.rmtree(previous_job)

    runtime_configuration = run_dir / "runtime_configuration.yaml"
    if runtime_configuration.exists():
        runtime_configuration.unlink()

    return run_dir, plot_dir


def main(
    date: str,
    location: str,
    time: str,
    stream: str,
    step: str,
    settings: ServiceSettings,
) -> None:
    """Prepare complete IFS meteorology, then run FLEXPART and Pyflexplot."""
    max_step = int(step)
    cycle = ForecastCycle(date=date, time=time, stream=stream)

    # Synchronous readiness gate. Any MARS/flexprep/validation failure raises
    # here, so FLEXPART is never launched with partial meteorology.
    meteorology_dir = prepare_meteorology(
        cycle=cycle,
        max_step=max_step,
        settings=settings,
    )

    run_dir, plot_dir = _prepare_runtime_directories(
        date=date,
        time=time,
        location=location,
        settings=settings,
    )
    configuration = _single_run_configuration(
        date,
        time,
        max_step,
        settings.main.workflow.emission_duration_hours,
    )
    run_variables = {
        "DATE": date,
        "TIME": time,
        "STREAM": stream,
        "STEP": step,
        "LOCATION": location,
        "METEO_DIR": str(meteorology_dir),
        "FLEXPART_RUN_DIR": str(run_dir),
        "PLOT_DIR": str(plot_dir),
        "RELEASE_SITE_NAME": location,
        "PRESET": settings.main.workflow.plotting_preset,
        **configuration,
    }

    run_component(
        service="flexpart",
        settings=settings,
        variables=run_variables,
    )

    run_component(
        service="pyflexplot",
        settings=settings,
        variables=run_variables,
    )
