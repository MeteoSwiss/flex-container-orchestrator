"""Load workflow configuration from an external YAML file."""

from pathlib import Path

from flex_container_orchestrator.config.service_settings import ServiceSettings


def load_settings(config_path: Path) -> ServiceSettings:
    """Load and validate the workflow configuration.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        Validated service settings.

    Raises:
        FileNotFoundError: When the configuration file does not exist.
    """
    resolved_path = config_path.expanduser().resolve()

    if not resolved_path.is_file():
        raise FileNotFoundError(
            f"Workflow configuration file not found: {resolved_path}"
        )

    return ServiceSettings(
        settings_file_names=resolved_path.name,
        settings_dirname=str(resolved_path.parent),
    )
