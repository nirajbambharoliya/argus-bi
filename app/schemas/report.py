from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.storage.models import ReportStatus


class ReportCreate(BaseModel):
    company: str = Field(..., min_length=1, max_length=128)
    query: str = Field(..., min_length=3)


class ReportOut(BaseModel):
    id: UUID
    company: str
    query: str
    status: ReportStatus
    content: Optional[str]
    confidence_score: Optional[float]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportListOut(BaseModel):
    items: List[ReportOut]
    total: int
