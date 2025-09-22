from __future__ import annotations

from pydantic import BaseModel, Field

class AdviceRequest(BaseModel):
    ph: float | None = Field(None, description="pH value (0–14)")
    do: float | None = Field(None, description="Dissolved Oxygen (mg/L, 0–20)")
    time_of_day: str | None = Field(None, description="Time of day for DO measurement (morning/evening)")
    ammonia: float | None = Field(None, description="Ammonia (mg/L). Lower is better; required <0.5 mg/L, optimal <0.15 mg/L")

class AdviceResponse(BaseModel):
    band: str
    action: str
    source: dict
    input_values: dict
