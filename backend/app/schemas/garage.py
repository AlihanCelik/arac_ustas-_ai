from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class VehicleBase(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=80, examples=["Aile Arabası"])
    make: str = Field(..., min_length=2, max_length=60, examples=["Volkswagen"])
    model: str = Field(..., min_length=1, max_length=80, examples=["Golf"])
    year: Optional[int] = Field(default=None, ge=1909, le=2030, examples=[2018])
    engine: Optional[str] = Field(default=None, max_length=80, examples=["1.4 TSI 150 HP"])
    fuel_type: Optional[str] = Field(
        default=None,
        max_length=40,
        examples=["Benzinli", "Dizel", "LPG", "Hibrit", "Tam Elektrikli"],
    )
    transmission: Optional[str] = Field(default=None, max_length=40, examples=["DSG Otomatik", "Manuel"])
    mileage_km: Optional[int] = Field(default=None, ge=0, le=2_000_000, examples=[115000])
    notes: Optional[str] = Field(default=None, max_length=500, examples=["Triger 105.000 km'de değişti"])


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=80)
    make: Optional[str] = Field(default=None, min_length=2, max_length=60)
    model: Optional[str] = Field(default=None, min_length=1, max_length=80)
    year: Optional[int] = Field(default=None, ge=1909, le=2030)
    engine: Optional[str] = Field(default=None, max_length=80)
    fuel_type: Optional[str] = Field(default=None, max_length=40)
    transmission: Optional[str] = Field(default=None, max_length=40)
    mileage_km: Optional[int] = Field(default=None, ge=0, le=2_000_000)
    notes: Optional[str] = Field(default=None, max_length=500)


class VehicleOut(VehicleBase):
    id: str
    created_at: str
    updated_at: str


class CatalogMakesResponse(BaseModel):
    total: int
    makes: List[str]


class CatalogModelsResponse(BaseModel):
    make: str
    total: int
    models: List[str]
