
from pydantic import BaseModel, Field


class ImplementationPhase(BaseModel):
    phase: str
    objective: str
    tasks: list[str] = Field(default_factory=list)


class PlannedTechnologyStack(BaseModel):
    backend_language: str | None = None
    backend_framework: str | None = None
    frontend_framework: str | None = None
    frontend_technologies: list[str] = Field(default_factory=list)
    database: str | None = None
    orm: str | None = None
    architecture: str | None = None


class DevelopmentPlan(BaseModel):
    project_title: str
    project_summary: str
    architecture: str

    technology_stack: PlannedTechnologyStack

    backend_modules: list[str] = Field(default_factory=list)
    frontend_modules: list[str] = Field(default_factory=list)
    api_endpoints: list[str] = Field(default_factory=list)
    database_entities: list[str] = Field(default_factory=list)

    implementation_phases: list[ImplementationPhase] = Field(
        default_factory=list
    )

    dependencies: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
