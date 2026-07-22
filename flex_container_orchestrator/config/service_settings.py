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


class WorkflowSettings(BaseModel):
    release_site_name: str
    plotting_preset: str


class AppSettings(BaseModel):
    app_name: str
    time_settings: TimeSettings
    db: DBTableSettings
    runtime: RuntimeSettings
    workflow: WorkflowSettings


class ServiceSettings(BaseServiceSettings):
    logging: LoggingSettings
    main: AppSettings
