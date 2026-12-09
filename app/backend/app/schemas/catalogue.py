from datetime import datetime

from pydantic import Field

from app.schemas import CamelModel

SLUG = r"^[a-z0-9]+(?:[.-][a-z0-9]+)*$"


class ProcedureStep(CamelModel):
    id: str
    title: str
    goal: str


class ProcedureItem(CamelModel):
    id: str
    name: str


class ProcedureMetric(ProcedureItem):
    unit: str


class ProcedureSummary(CamelModel):
    title: str
    validation_status: str
    disclaimer: str | None = None
    steps: list[ProcedureStep]
    instruments: list[ProcedureItem]
    metrics: list[ProcedureMetric]
    errors: list[ProcedureItem]


class VersionOut(CamelModel):
    version: str
    status: str
    min_runtime: str | None
    validation_status: str | None
    manifest_sha256: str | None
    error: str | None = None
    procedure: ProcedureSummary | None = None
    created_at: datetime
    published_at: datetime | None


class SimulationSummary(CamelModel):
    id: str
    title: str
    anatomical_region: str | None
    procedure_category: str | None
    level: str | None
    latest_version: str | None = None


class SimulationDetail(SimulationSummary):
    description: str
    hardware: list[str]
    interaction_modes: list[str]
    limitations: list[str]
    versions: list[VersionOut]


class SimulationCreate(CamelModel):
    id: str = Field(pattern=SLUG, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    anatomical_region: str | None = Field(None, max_length=100)
    procedure_category: str | None = Field(None, max_length=100)
    level: str | None = Field(None, max_length=50)
    hardware: list[str] = []
    interaction_modes: list[str] = []
    limitations: list[str] = []


class SimulationPatch(CamelModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    anatomical_region: str | None = Field(None, max_length=100)
    procedure_category: str | None = Field(None, max_length=100)
    level: str | None = Field(None, max_length=50)
    hardware: list[str] | None = None
    interaction_modes: list[str] | None = None
    limitations: list[str] | None = None
