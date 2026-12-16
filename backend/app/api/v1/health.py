from __future__ import annotations

from fastapi import APIRouter, Request

from backend.app.schemas.system import HealthResponse

router = APIRouter(tags=["Sistem"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Sistem, RAG Bilgi Bankası, Veritabanı ve LLM sağlık durumu",
)
async def health_check(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    db = request.app.state.db
    rag = request.app.state.rag
    llm = request.app.state.llm

    db_ok = db.ping()
    llm_ok = await llm.health_check()
    kb_stats = rag.stats()

    status_text = "ok" if db_ok else "degraded"
    return HealthResponse(
        status=status_text,
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_ok=db_ok,
        llm_provider=llm.provider_name,
        llm_model=llm.model_name,
        llm_reachable=llm_ok,
        knowledge_base=kb_stats,
    )
