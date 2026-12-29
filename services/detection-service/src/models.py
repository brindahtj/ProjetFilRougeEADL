# detection-service/src/models.py
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class PollutionMessage(BaseModel):
    city: str
    zone: str | None = None
    pollutant: str | None = None
    value: float | None = None
    unit: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    timestamp: datetime | None = None


class TrafficMessage(BaseModel):
    city: str
    zone: str | None = None
    street: str | None = None
    section_id: str | None = None
    q: float | None = None
    latitude: float | None = None
    longitude: float | None = None
    timestamp: datetime | None = None


class AlertEvent(BaseModel):
    type: str  # pollution | traffic | correlation
    level: str  # WARNING | CRITICAL
    title: str
    message: str
    city: str | None = None
    zone: str | None = None
    street: str | None = None
    section_id: str | None = None
    pollutant: str | None = None
    value: float | None = None
    unit: str | None = None
    timestamp: datetime | None = None
    source: str | None = "detection-service"
    metadata: dict[str, Any] | None = {}
