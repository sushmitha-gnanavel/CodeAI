from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class WorkflowProjectGenerationRequest(BaseModel):
    generate_tests: bool = True
    run_tests: bool = False
    execute: bool = False

class WorkflowCreateRequest(BaseModel):
    requirements: str = Field(..., min_length=1, max_length=50000)
    programming_language: str = Field(..., min_length=1, max_length=50)

    execution_mode: Literal["autonomous", "review"] = "autonomous"

    @field_validator("requirements", "programming_language")
    @classmethod
    def validate_not_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    requirements: str
    programming_language: str
    technology_stack:dict | None = None
    status: str
    created_at: datetime
    updated_at: datetime
    execution_mode: str


class UserStoryCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=10000)
    priority: str = "medium"

    @field_validator("title", "description")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in {"high", "medium", "low"}:
            raise ValueError("Priority must be high, medium, or low.")
        return value


class UserStoryUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1, max_length=10000)
    priority: str | None = None

    @field_validator("title", "description")
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")

        return value

    @field_validator("priority")
    @classmethod
    def validate_optional_priority(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip().lower()
        if value not in {"high", "medium", "low"}:
            raise ValueError("Priority must be high, medium, or low.")

        return value

    @model_validator(mode="after")
    def validate_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")

        return self


class UserStoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workflow_id: str
    title: str
    description: str
    priority: str
    approved: bool
    position: int


class UserStoryListResponse(BaseModel):
    stories: list[UserStoryResponse]
    total: int


class TestScenarioCreateRequest(BaseModel):
    user_story_id: int = Field(..., gt=0)
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=10000)
    priority: str = "medium"
    preconditions: list[str] = Field(default_factory=list, max_length=30)
    steps: list[str] = Field(..., min_length=1, max_length=50)
    expected_result: str = Field(..., min_length=1, max_length=10000)

    @field_validator("title", "description", "expected_result")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in {"high", "medium", "low"}:
            raise ValueError("Priority must be high, medium, or low.")
        return value

    @field_validator("preconditions", "steps")
    @classmethod
    def validate_list_items(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("List items cannot be empty.")
        return cleaned


class TestScenarioUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1, max_length=10000)
    priority: str | None = None
    preconditions: list[str] | None = Field(default=None, max_length=30)
    steps: list[str] | None = Field(default=None, min_length=1, max_length=50)
    expected_result: str | None = Field(default=None, min_length=1, max_length=10000)

    @field_validator("title", "description", "expected_result")
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("priority")
    @classmethod
    def validate_optional_priority(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip().lower()
        if value not in {"high", "medium", "low"}:
            raise ValueError("Priority must be high, medium, or low.")
        return value

    @field_validator("preconditions", "steps")
    @classmethod
    def validate_optional_list_items(
        cls, value: list[str] | None
    ) -> list[str] | None:
        if value is None:
            return value
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("List items cannot be empty.")
        return cleaned

    @model_validator(mode="after")
    def validate_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class TestScenarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workflow_id: str
    user_story_id: int
    scenario_id: str | None
    title: str
    description: str
    priority: str
    preconditions: list[str]
    steps: list[str]
    expected_result: str
    approved: bool
    position: int


class TestScenarioListResponse(BaseModel):
    scenarios: list[TestScenarioResponse]
    total: int
