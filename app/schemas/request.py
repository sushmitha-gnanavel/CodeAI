from typing import Optional
from pydantic import BaseModel, Field
class GenerateRequest(BaseModel):
    prompt: str = Field(
        ...,
        min_length=1,
        max_length=50000
    )
    code: Optional[str] = Field(
        default=None,
        max_length=100000
    )
    language: Optional[str] = Field(
        default=None,
        max_length=50
    )