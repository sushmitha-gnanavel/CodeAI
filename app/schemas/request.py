
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class GenerateRequest(BaseModel):
    prompt: str = Field(
        ...,
        min_length=1,
        max_length=50000,
    )

    code: Optional[str] = Field(
        default=None,
        max_length=100000,
    )

    language: Optional[str] = Field(
        default=None,
        max_length=50,
    )

    need_user_story: bool = Field(
        default=False,
    )

    run_tests: bool = Field(
        default=False,
    )

    user_story: Optional[str] = Field(
        default=None,
        max_length=10000,
    )

    @model_validator(mode="after")
    def validate_user_story(self):
     if self.need_user_story:
        if not self.user_story or not self.user_story.strip():
            raise ValueError(
                "A user story is required when user-story testing is enabled."
            )

     if self.run_tests and not self.need_user_story:
        raise ValueError(
            "Test execution requires user-story testing to be enabled."
        )

     return self
