"""Command-line interface for the FLEXPART workflow orchestrator."""

import argparse
import logging
from pathlib import Path
import subprocess
from time import monotonic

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
        help="Predefined release site from the FLEXPART runtime configuration",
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


def print_success_summary(
    *,
    cycle,
    location: str,
    max_step: int,
    plot_dir: Path | str,
    elapsed_seconds: float,
) -> None:
    """Print a summary after the complete workflow has succeeded."""
    plot_dir = Path(plot_dir).resolve()
    pdfs = sorted(plot_dir.rglob("*.pdf"))

    elapsed_minutes = elapsed_seconds / 60

    print()
    print("=" * 60)
    print("FLEXPART-IFS workflow completed successfully")
    print("=" * 60)
    print(f"Forecast cycle : {cycle.date} {cycle.time} UTC")
    print(f"Release site   : {location}")
    print(f"Duration       : {max_step} hours")
    print(f"Elapsed time   : {elapsed_minutes:.1f} minutes")
    print(f"Plots          : {plot_dir}")

    if pdfs:
        print()
        print("Generated plots:")
        for pdf in pdfs:
            print(f"  - {pdf.relative_to(plot_dir)}")

    print("=" * 60)


def main() -> None:
    """Run the FLEXPART workflow orchestrator."""
    started_at = monotonic()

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

    print_success_summary(
        cycle=cycle,
        location=args.location,
        max_step=max_step,
        plot_dir=settings.main.runtime.plot_dir,
        elapsed_seconds=monotonic() - started_at,
    )


if __name__ == "__main__":
    main()
