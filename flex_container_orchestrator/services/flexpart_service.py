"""Run the FLEXPART workflow components."""

import logging
import os
import subprocess

from flex_container_orchestrator.config.service_settings import ServiceSettings
from flex_container_orchestrator.domain.lead_time_aggregator import run_aggregator

logger = logging.getLogger(__name__)


def run_component(
    service: str,
    settings: ServiceSettings,
    variables: dict[str, str],
) -> None:
    """Run one short-lived Docker Compose service."""

    environment = os.environ.copy()
    environment.update(
        {key: str(value) for key, value in variables.items()}
    )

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


def main(
    date: str,
    location: str,
    time: str,
    stream: str,
    step: str,
    settings: ServiceSettings,
) -> None:
    """Run preprocessing and any eligible FLEXPART simulations."""

    base_variables = {
        "DATE": date,
        "TIME": time,
        "STREAM": stream,
        "STEP": step,
        "LOCATION": location,
        "MAIN__DB_PATH": settings.main.db.path,

        # Compose parses variables for all services, even when only one is run.
        "RELEASE_SITE_NAME": "",
        "IBDATE": "",
        "IBTIME": "",
        "IEDATE": "",
        "IETIME": "",
        "FORECAST_DATETIME": "",
        "PRESET": "",
    }

    run_component(
        service="flexprep",
        settings=settings,
        variables=base_variables,
    )

    logger.info("Preprocessing container completed successfully.")

    configurations = run_aggregator(
        date=date,
        time=time,
        step=int(step),
        settings=settings,
    )

    logger.info(
        "Aggregator created %d FLEXPART configuration(s).",
        len(configurations),
    )

    for configuration in configurations:
        run_variables = {
            **base_variables,
            "RELEASE_SITE_NAME": (
                settings.main.workflow.release_site_name
            ),
            "PRESET": settings.main.workflow.plotting_preset,
            "IBDATE": configuration["IBDATE"],
            "IBTIME": configuration["IBTIME"],
            "IEDATE": configuration["IEDATE"],
            "IETIME": configuration["IETIME"],
            "FORECAST_DATETIME": configuration["FORECAST_DATETIME"],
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
