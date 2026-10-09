from typing import Optional

from pydantic import BaseModel


class CodeBlock(BaseModel):
    language: Optional[str] = None
    filename: Optional[str] = None
    code: str


class GenerateResponseData(BaseModel):
    generated_code: str
    code_blocks: list[CodeBlock]


class APIResponse(BaseModel):
    request_id: str
    status: str
    message: str
    data: Optional[GenerateResponseData] = None