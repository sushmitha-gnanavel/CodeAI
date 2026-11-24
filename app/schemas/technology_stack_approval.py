
from pydantic import BaseModel, Field

from app.schemas.technology_stack import TechnologyStack


class TechnologyStackApprovalRequest(BaseModel):
    technology_stack: TechnologyStack = Field(...)
