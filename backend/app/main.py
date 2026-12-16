from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1.router import api_v1_router
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import Database
from backend.app.core.logging import setup_logging
from backend.app.middleware.http import ObservabilityAndRateLimitMiddleware
from backend.app.services.chat_service import ChatService
from backend.app.services.llm_service import BaseLLMProvider, build_llm_provider
from backend.app.services.rag_service import RAGService

logger = logging.getLogger("arac_ustasi.app")


def create_app(
    settings: Optional[Settings] = None,
    llm_provider: Optional[BaseLLMProvider] = None,
    rag_service: Optional[RAGService] = None,
) -> FastAPI:
    """
    FastAPI uygulama fabrikası (App Factory).
    Testlerde izole SQLite DB ve mock LLM enjekte edebilmek için bağımlılıkları parametre olarak kabul eder.
    """
    cfg = settings or get_settings()
    setup_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("Araç Ustası AI Backend başlatılıyor (env=%s)...", cfg.app_env)
        db = Database(cfg.database_path)
        rag = rag_service or RAGService(clean_dir=cfg.clean_data_dir, ollama_url=cfg.ollama_url)
        llm = llm_provider or build_llm_provider(cfg)
        chat_service = ChatService(db=db, rag=rag, llm=llm, settings=cfg)

        app.state.settings = cfg
        app.state.db = db
        app.state.rag = rag
        app.state.llm = llm
        app.state.chat_service = chat_service

        kb = rag.stats()
        logger.info(
            "RAG hazır: OBD=%d | Motor=%d | Vaka=%d | Aile=%d | Bülten=%d | Vektör=%s",
            kb.obd_codes,
            kb.engines,
            kb.tr_cases,
            kb.tr_motor_families,
            kb.tr_recalls,
            "AKTİF" if kb.vector_search_active else "KELİME",
        )
        yield
        logger.info("Araç Ustası AI Backend kapatılıyor...")
        await llm.aclose()

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description=(
            "Türkiye'ye özgü Hibrit RAG + Fine-Tuned `Qwen2.5-7B-Instruct` otomotiv arıza teşhis API'si.\n\n"
            "- **Sohbet & SSE Akış:** `/api/v1/chat` ve `/api/v1/chat/stream`\n"
            "- **Garaj & Katalog:** `/api/v1/garage/vehicles` ve `/api/v1/garage/catalog/*`\n"
            "- **ELM327 / OBD-II:** `/api/v1/obd/{code}` ve `/api/v1/obd/analyze`"
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=cfg.cors_origins != ["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(
        ObservabilityAndRateLimitMiddleware,
        rate_limit_per_minute=cfg.rate_limit_per_minute,
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        req_id = getattr(request.state, "request_id", None)
        logger.exception("Beklenmeyen sunucu hatası [req=%s]: %s", req_id, exc)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Beklenmeyen bir sunucu hatası oluştu.",
                "request_id": req_id,
            },
        )

    @app.get("/", include_in_schema=False)
    async def root():
        return {
            "service": cfg.app_name,
            "version": cfg.app_version,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    app.include_router(api_v1_router)
    return app


app = create_app()
