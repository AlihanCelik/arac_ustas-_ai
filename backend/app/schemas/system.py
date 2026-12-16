from __future__ import annotations

from typing import Optional
from pydantic import BaseModel


class KnowledgeBaseStats(BaseModel):
    obd_codes: int
    engines: int
    tr_cases: int
    tr_motor_families: int
    tr_recalls: int
    vector_search_active: bool
    vector_provider: Optional[str] = None
    vector_model: Optional[str] = None
    vector_dim: Optional[int] = None


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str
    database_ok: bool
    llm_provider: str
    llm_model: str
    llm_reachable: bool
    knowledge_base: KnowledgeBaseStats
