from pydantic import BaseModel, Field

from flex_container_orchestrator.config.base_settings import BaseServiceSettings
from flex_container_orchestrator.config.logger import LoggingSettings


class TimeSettings(BaseModel):
    """Legacy event-driven timing settings.

    The EWC command-line workflow does not consume these values, but defaults
    are retained so older helper code/configuration remains loadable.
    """

    tincr: int = 1
    tdelta: int = 6
    tfreq_f: int = 6
    tfreq: int = 6


class DBTableSettings(BaseModel):
    """Legacy event-driven database settings."""

    path: str = "./runtime/database"
    name: str = "sqlite3-db"


class RuntimeSettings(BaseModel):
    compose_file: str
    run_dir: str = "./runtime/runs"
    plot_dir: str = "./runtime/plots"


class FlexprepSettings(BaseModel):
    output_dir: str
    area: tuple[float, float, float, float] = (65.0, -10.0, 35.0, 47.0)
    grid: tuple[float, float] = (0.25, 0.25)
    max_level: int = 137
    mars_class: str = "od"
    expver: str = "1"


class WorkflowSettings(BaseModel):
    # The EWC runtime gets the release site from --location. Keep this optional
    # only for compatibility with older configuration files.
    release_site_name: str | None = None
    plotting_preset: str
    emission_duration_hours: int = 1


class AppSettings(BaseModel):
    # These three fields belonged to the previous event-driven orchestrator.
    # Defaults keep that configuration loadable without forcing the EWC
    # blueprint to provide values it does not use.
    app_name: str = "flex-container-orchestrator"
    time_settings: TimeSettings = Field(default_factory=TimeSettings)
    db: DBTableSettings = Field(default_factory=DBTableSettings)

    runtime: RuntimeSettings
    flexprep: FlexprepSettings
    workflow: WorkflowSettings


class ServiceSettings(BaseServiceSettings):
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    main: AppSettings
