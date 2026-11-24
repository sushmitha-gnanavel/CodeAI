
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class TechnologyChoice(BaseModel):
    name: str | None = None

    source: Literal[
        "explicit",
        "inferred",
        "unspecified",
        "not_required",
    ] = "unspecified"

    reason: str | None = None

    @model_validator(mode="after")
    def validate_choice(self):
        if self.source in ("unspecified", "not_required"):
            if self.name is not None:
                raise ValueError(
                    "Unspecified or not-required choices cannot have a name."
                )

        elif not self.name:
            raise ValueError(
                "Explicit or inferred technologies must have a name."
            )

        return self


class BackendStack(BaseModel):
    language: TechnologyChoice = Field(
        default_factory=TechnologyChoice
    )

    framework: TechnologyChoice = Field(
        default_factory=TechnologyChoice
    )



class FrontendStack(BaseModel):
    framework: TechnologyChoice = Field(
        default_factory=TechnologyChoice
    )

    technologies: list[TechnologyChoice] = Field(
        default_factory=list
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_technologies(cls, value):
        if not isinstance(value, dict):
            return value

        value = value.copy()
        technologies = value.get("technologies", [])

        if isinstance(technologies, list):
            normalized = []

            for technology in technologies:
                if isinstance(technology, str):
                    normalized.append({
                        "name": technology,
                        "source": "inferred",
                        "reason": "AI suggestion; requires confirmation."
                    })
                else:
                    normalized.append(technology)

            value["technologies"] = normalized

        return value



class TechnologyStack(BaseModel):
    backend: BackendStack = Field(
        default_factory=BackendStack
    )

    frontend: FrontendStack = Field(
        default_factory=FrontendStack
    )

    database: TechnologyChoice = Field(
        default_factory=TechnologyChoice
    )

    orm: TechnologyChoice = Field(
        default_factory=TechnologyChoice
    )

    architecture: TechnologyChoice = Field(
        default_factory=TechnologyChoice
    )

    conflicts: list[str] = Field(default_factory=list)

    clarifications: list[str] = Field(default_factory=list)

    requires_confirmation: bool = True
    approved: bool = False
