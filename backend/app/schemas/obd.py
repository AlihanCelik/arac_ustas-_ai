from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LivePIDInput(BaseModel):
    """ELM327 OBD-II adaptöründen veya kullanıcıdan gelen canlı sensör değerleri."""

    battery_voltage_v: Optional[float] = Field(default=None, ge=5.0, le=30.0, examples=[11.7])
    engine_running: Optional[bool] = Field(default=True)
    coolant_temp_c: Optional[int] = Field(default=None, ge=-40, le=160, examples=[112])
    stft_pct: Optional[float] = Field(default=None, ge=-100.0, le=100.0, examples=[18.5])
    ltft_pct: Optional[float] = Field(default=None, ge=-100.0, le=100.0, examples=[21.0])
    dpf_diff_pressure_mbar: Optional[int] = Field(default=None, ge=0, le=1000, examples=[165])
    dsg_mechatronic_bar: Optional[int] = Field(default=None, ge=0, le=100, examples=[28])


class OBDCodeDetail(BaseModel):
    code: str
    code_type: str
    fuel_compatibility: str
    fuel_compatibility_tr: str
    description_en: str
    description_tr: Optional[str] = None


class OBDAnalyzeRequest(BaseModel):
    codes: List[str] = Field(default_factory=list, examples=[["P0171", "P0300"]])
    vehicle_id: Optional[str] = Field(default=None, description="Garajdaki kayıtlı araç ID'si")
    vehicle_text: Optional[str] = Field(
        default=None,
        max_length=200,
        examples=["2018 Volkswagen Golf 1.4 TSI Benzinli"],
    )
    symptom_text: Optional[str] = Field(
        default=None,
        max_length=1000,
        examples=["Rölantide dalgalanma ve ıslık sesi var"],
    )
    live_pids: Optional[LivePIDInput] = None
    include_ai_explanation: bool = Field(
        default=False,
        description="True ise LLM'den tam Türkçe usta yorumu da üretir; False ise anlık deterministik RAG analizi döner.",
    )
    save_scan: bool = Field(default=True)


class OBDAnalyzeResponse(BaseModel):
    scan_id: Optional[str] = None
    codes_found: List[OBDCodeDetail]
    unknown_codes: List[str]
    correlations: List[str]
    pid_findings: List[str]
    emergency_level: str  # "red" | "yellow" | "green" | "unknown"
    can_drive: Optional[bool] = None
    fuel_mismatch: bool = False
    matched_vehicle: Optional[str] = None
    matched_engine_family: Optional[str] = None
    rag_context: str
    ai_explanation: Optional[str] = None


class OBDScanRecord(BaseModel):
    id: str
    vehicle_id: Optional[str] = None
    codes: List[str]
    live_pids: Optional[Dict[str, Any]] = None
    emergency_level: str
    can_drive: Optional[bool] = None
    fuel_mismatch: bool
    summary: Dict[str, Any]
    created_at: str
