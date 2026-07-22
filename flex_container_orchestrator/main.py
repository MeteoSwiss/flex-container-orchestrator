"""Command-line interface for the FLEXPART workflow orchestrator."""

import argparse
import logging
from pathlib import Path
import subprocess

from pydantic import ValidationError

from flex_container_orchestrator.config import logger as logging_config
from flex_container_orchestrator.config.loader import load_settings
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

    parser.add_argument(
        "--date",
        type=str,
        required=True,
        help="Date parameter in format YYYYMMDD",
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
        required=True,
        help="Time parameter in format HH",
    )

    parser.add_argument(
        "--step",
        type=str,
        required=True,
        help="Forecast step parameter",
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
        flexpart_service.main(
            date=args.date,
            location=args.location,
            time=args.time,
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
