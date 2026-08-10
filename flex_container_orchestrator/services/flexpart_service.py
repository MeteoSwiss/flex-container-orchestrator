"""Run the FLEXPART workflow components."""

import datetime as dt
import logging
import os
import subprocess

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


def _single_run_configuration(date: str, time: str, step: int) -> dict[str, str]:
    """Build one run spanning the flexprep validity times 1..N."""
    reference_time = dt.datetime.strptime(f"{date}{time}", "%Y%m%d%H")
    start_time = reference_time + dt.timedelta(hours=1)
    end_time = reference_time + dt.timedelta(hours=step)

    return {
        "IBDATE": start_time.strftime("%Y%m%d"),
        "IBTIME": start_time.strftime("%H"),
        "IEDATE": end_time.strftime("%Y%m%d"),
        "IETIME": end_time.strftime("%H"),
        "FORECAST_DATETIME": reference_time.strftime("%Y%m%d%H%M"),
    }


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

    configuration = _single_run_configuration(date, time, max_step)
    run_variables = {
        "DATE": date,
        "TIME": time,
        "STREAM": stream,
        "STEP": step,
        "LOCATION": location,
        "MAIN__DB_PATH": settings.main.db.path,
        "METEO_DIR": str(meteorology_dir),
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
