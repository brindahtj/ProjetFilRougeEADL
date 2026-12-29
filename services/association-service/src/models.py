from datetime import datetime

from pydantic import BaseModel


class PollutionMeasurement(BaseModel):
    city: str
    zone: str | None
    pollutant: str
    value: float
    latitude: float | None
    longitude: float | None
    timestamp: datetime


class TrafficMeasurement(BaseModel):
    city: str
    zone: str | None
    street: str
    section_id: str
    q: float
    latitude: float | None
    longitude: float | None
    timestamp: datetime


class AssociatedData(BaseModel):
    city: str
    zone: str | None
    pollution_count: int
    traffic_count: int
    pollution_avg: float
    traffic_avg: float
    time_window: str  # "HH:MM"
    timestamp: datetime
