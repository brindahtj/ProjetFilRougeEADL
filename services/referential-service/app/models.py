# services/referential-service/app/models.py
from datetime import datetime

from pydantic import BaseModel


class ThresholdResponse(BaseModel):
    id: int
    key: str
    value: float
    pollutant: str | None = None
    metric: str | None = None
    unit: str | None = None
    description: str | None = None
    version: int = 1
    active: bool = True
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ThresholdCreate(BaseModel):
    key: str
    value: float
    pollutant: str | None = None
    metric: str | None = None
    unit: str | None = None
    description: str | None = None
