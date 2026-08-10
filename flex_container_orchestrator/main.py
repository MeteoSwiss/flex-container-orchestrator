"""Command-line interface for the FLEXPART workflow orchestrator."""

import argparse
import logging
from pathlib import Path
import subprocess

from pydantic import ValidationError

from flex_container_orchestrator.config import logger as logging_config
from flex_container_orchestrator.config.loader import load_settings
from flex_container_orchestrator.domain.forecast_cycle import (
    explicit_cycle,
    resolve_latest_complete_cycle,
)
from flex_container_orchestrator.services import flexpart_service

logger = logging.getLogger(__name__)


def create_argument_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--config",
        type=Path,
        default=Path("/etc/flexpart-ifs/workflow.yml"),
        help=(
            "Path to the workflow configuration file "
            "(default: /etc/flexpart-ifs/workflow.yml)"
        ),
    )

    forecast_group = parser.add_mutually_exclusive_group(required=True)
    forecast_group.add_argument(
        "--latest",
        action="store_true",
        help="Use the latest complete IFS forecast cycle available in MARS",
    )
    forecast_group.add_argument(
        "--date",
        type=str,
        help="Explicit IFS forecast date in format YYYYMMDD",
    )

    parser.add_argument(
        "--location",
        type=str,
        required=True,
        help=(
            "S3 object prefix, for example "
            "s3://flexpart-input/P1S011818000011900001"
        ),
    )

    parser.add_argument(
        "--time",
        type=str,
        help="Explicit IFS cycle time: 00, 06, 12, or 18",
    )

    parser.add_argument(
        "--step",
        type=str,
        required=True,
        help="Maximum forecast lead time in hours, for example 24",
    )

    return parser


def main() -> None:
    """Run the FLEXPART workflow orchestrator."""
    parser = create_argument_parser()
    args = parser.parse_args()

    try:
        settings = load_settings(args.config)
    except (FileNotFoundError, ValidationError) as error:
        parser.error(str(error))

    # Configure logging only after the external configuration has been loaded.
    logging_config.apply_logging_settings(settings.logging)

    try:
        max_step = int(args.step)
    except ValueError as error:
        parser.error("--step must be an integer number of forecast hours")
        raise AssertionError from error  # pragma: no cover

    try:
        if args.latest:
            cycle = resolve_latest_complete_cycle(max_step=max_step)
        else:
            if args.time is None:
                parser.error("--time is required when --date is used")
            cycle = explicit_cycle(args.date, args.time)
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))

    try:
        flexpart_service.main(
            date=cycle.date,
            location=args.location,
            time=cycle.time,
            stream=cycle.stream,
            step=args.step,
            settings=settings,
        )
    except subprocess.CalledProcessError as error:
        logger.error(
            "Workflow component failed with exit code %s.",
            error.returncode,
        )
        raise SystemExit(error.returncode) from error
    except Exception as error:
        logger.exception("Workflow execution failed.")
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
