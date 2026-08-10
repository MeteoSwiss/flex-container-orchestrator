from pydantic import BaseModel

from flex_container_orchestrator.config.base_settings import BaseServiceSettings
from flex_container_orchestrator.config.logger import LoggingSettings


class TimeSettings(BaseModel):
    tincr: int
    tdelta: int
    tfreq_f: int
    tfreq: int


class DBTableSettings(BaseModel):
    path: str
    name: str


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
    release_site_name: str
    plotting_preset: str
    emission_duration_hours: int = 1


class AppSettings(BaseModel):
    app_name: str
    time_settings: TimeSettings
    db: DBTableSettings
    runtime: RuntimeSettings
    flexprep: FlexprepSettings
    workflow: WorkflowSettings


class ServiceSettings(BaseServiceSettings):
    logging: LoggingSettings
    main: AppSettings
