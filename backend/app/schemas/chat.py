from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.schemas.obd import LivePIDInput


class DiagnosticsMeta(BaseModel):
    """Mobil/Web arayüzünde anında rozet/kart çizmek için yapılandırılmış RAG özeti."""

    emergency_level: str = Field(..., examples=["red", "yellow", "green", "unknown"])
    can_drive: Optional[bool] = None
    fuel_mismatch: bool = False
    needs_clarification: bool = False
    obd_codes: List[str] = Field(default_factory=list)
    correlations: List[str] = Field(default_factory=list)
    pid_findings: List[str] = Field(default_factory=list)
    matched_vehicle: Optional[str] = None
    matched_engine_family: Optional[str] = None
    rag_blocks: List[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2500, examples=["2018 Golf 1.4 TSI P2002 kodu çıktı"])
    session_id: Optional[str] = Field(default=None, description="Boşsa yeni sohbet oturumu açılır")
    vehicle_id: Optional[str] = Field(default=None, description="Garajdaki araç profilini bağlar")
    obd_codes: List[str] = Field(default_factory=list, description="Opsiyonel ELM327 arıza kodları")
    live_pids: Optional[LivePIDInput] = None
    include_rag_context: bool = Field(default=False, description="Debug için ham RAG bağlamını da döndür")


class ChatResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    diagnostics: DiagnosticsMeta
    model: str
    provider: str
    latency_ms: float
    rag_context: Optional[str] = None


class ChatMessageOut(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: str


class SessionSummaryOut(BaseModel):
    id: str
    title: str
    vehicle_id: Optional[str] = None
    active_make: Optional[str] = None
    message_count: int = 0
    created_at: str
    updated_at: str


class SessionDetailOut(BaseModel):
    id: str
    title: str
    vehicle_id: Optional[str] = None
    active_make: Optional[str] = None
    created_at: str
    updated_at: str
    messages: List[ChatMessageOut]
