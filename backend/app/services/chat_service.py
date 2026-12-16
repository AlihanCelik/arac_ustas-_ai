from __future__ import annotations

import asyncio
import json
import time
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from backend.app.core.config import Settings
from backend.app.core.database import Database
from backend.app.schemas.chat import ChatRequest, ChatResponse, DiagnosticsMeta
from backend.app.services.llm_service import BaseLLMProvider, LLMUnavailableError
from backend.app.services.rag_service import RAGService


def _sse_event(event: str, data: Dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class ChatService:
    """Çok turlu sohbet, garaj bağlama, RAG ve SSE streaming orkestratörü."""

    def __init__(
        self,
        db: Database,
        rag: RAGService,
        llm: BaseLLMProvider,
        settings: Settings,
    ):
        self.db = db
        self.rag = rag
        self.llm = llm
        self.settings = settings

    def _build_llm_messages(
        self,
        history_messages: List[Dict[str, Any]],
        user_question: str,
        rag_context: str,
    ) -> List[Dict[str, str]]:
        max_msgs = self.settings.max_history_turns * 2
        recent = history_messages[-max_msgs:] if history_messages else []
        follow_up_note = (
            "\n[TAKİP SORUSU TALİMATI: Önceki cevaptaki uzun şablonu baştan sona tekrarlama; "
            "yalnızca kullanıcının yeni sorusuna kısa, doğrudan ve bağlama sadık yanıt ver.]\n"
            if recent
            else ""
        )
        if rag_context:
            user_content = (
                f"DOĞRULANMIŞ BİLGİ BANKASI BAĞLAMI:\n{rag_context}{follow_up_note}"
                f"\nKULLANICI SORUSU:\n{user_question}"
            )
        else:
            user_content = f"{follow_up_note}{user_question}" if follow_up_note else user_question

        messages: List[Dict[str, str]] = [{"role": "system", "content": self.rag.system_prompt}]
        for m in recent:
            messages.append({"role": m["role"], "content": m["content"]})
        messages.append({"role": "user", "content": user_content})
        return messages

    async def _prepare_turn(
        self,
        req: ChatRequest,
        create_session_now: bool = False,
    ) -> Tuple[Optional[Dict[str, Any]], str, DiagnosticsMeta, List[Dict[str, str]], Optional[str]]:
        # 1. Garaj aracı doğrulama (verildiyse)
        vehicle: Optional[Dict[str, Any]] = None
        if req.vehicle_id:
            vehicle = self.db.get_vehicle(req.vehicle_id)
            if not vehicle:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Garaj aracı bulunamadı: {req.vehicle_id}",
                )

        # 2. Mevcut oturumu bul (yoksa sadece gerekirse oluştur)
        session: Optional[Dict[str, Any]] = None
        if req.session_id:
            session = self.db.get_session(req.session_id)
            if not session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Sohbet oturumu bulunamadı: {req.session_id}",
                )
            if vehicle is None and session.get("vehicle_id"):
                candidate_vehicle = self.db.get_vehicle(session["vehicle_id"])
                if candidate_vehicle:
                    cand_make = self.rag.detect_make(candidate_vehicle.get("make", ""))
                    sess_make = session.get("active_make")
                    # Oturumda kullanıcı başka bir markaya geçtiyse eski garaj aracını tekrar enjekte etme!
                    if not sess_make or not cand_make or sess_make == cand_make:
                        vehicle = candidate_vehicle
        elif create_session_now:
            title = req.message.strip().splitlines()[0][:80]
            session = self.db.create_session(title=title, vehicle_id=req.vehicle_id)

        max_history = self.settings.max_history_turns * 2
        history = self.db.list_recent_messages(session["id"], limit=max_history) if session else []
        prev_user_msgs = [m["content"] for m in history if m["role"] == "user"]

        enriched_query = self.rag.build_enriched_query(
            message=req.message,
            vehicle=vehicle,
            obd_codes=req.obd_codes,
            live_pids=req.live_pids,
        )

        # RAG aramasını event loop'u bloklamadan iş parçacığı havuzunda çalıştır
        rag_context, meta, updated_make = await asyncio.to_thread(
            self.rag.retrieve_for_turn,
            enriched_query,
            prev_user_msgs,
            session.get("active_make") if session else None,
        )

        llm_messages = self._build_llm_messages(history, enriched_query, rag_context)
        return session, rag_context, meta, llm_messages, updated_make

    async def chat(self, req: ChatRequest) -> ChatResponse:
        t0 = time.perf_counter()
        session, rag_context, meta, llm_messages, updated_make = await self._prepare_turn(
            req, create_session_now=False
        )

        try:
            answer = await self.llm.generate(llm_messages)
        except LLMUnavailableError as exc:
            # LLM başarısızsa DB'ye yarım user mesajı veya boş oturum yazma!
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "message": str(exc),
                    "diagnostics": meta.model_dump(),
                    "rag_context": rag_context,
                },
            ) from exc

        if session is None:
            title = req.message.strip().splitlines()[0][:80]
            session = self.db.create_session(
                title=title,
                vehicle_id=req.vehicle_id,
                active_make=updated_make,
            )
        else:
            self.db.update_session_state(
                session_id=session["id"],
                active_make=updated_make,
                vehicle_id=req.vehicle_id,
            )

        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        saved_turn = self.db.add_turn(
            session_id=session["id"],
            user_content=req.message,
            assistant_content=answer,
            user_metadata={"obd_codes": req.obd_codes, "vehicle_id": req.vehicle_id},
            assistant_metadata={
                "diagnostics": meta.model_dump(),
                "model": self.llm.model_name,
                "provider": self.llm.provider_name,
                "latency_ms": latency_ms,
            },
        )

        return ChatResponse(
            session_id=session["id"],
            message_id=saved_turn["id"],
            answer=answer,
            diagnostics=meta,
            model=self.llm.model_name,
            provider=self.llm.provider_name,
            latency_ms=latency_ms,
            rag_context=rag_context if req.include_rag_context else None,
        )

    async def chat_stream(self, req: ChatRequest) -> AsyncIterator[str]:
        """
        SSE akış protokolü:
          1. event: meta  -> Anında RAG acil durum/OBD/araç kartı (LLM ilk tokenından önce!)
          2. event: token -> Canlı model token parçaları
          3. event: done  -> Atomik kaydedilmiş message_id ve toplam süre
        Not: Akış yarıda koparsa DB'ye yarım `user` mesajı yazılmaz.
        """
        t0 = time.perf_counter()
        session, rag_context, meta, llm_messages, updated_make = await self._prepare_turn(
            req, create_session_now=True
        )
        assert session is not None

        meta_payload: Dict[str, Any] = {
            "session_id": session["id"],
            "diagnostics": meta.model_dump(),
            "model": self.llm.model_name,
            "provider": self.llm.provider_name,
        }
        if req.include_rag_context:
            meta_payload["rag_context"] = rag_context
        yield _sse_event("meta", meta_payload)

        chunks: List[str] = []
        try:
            async for delta in self.llm.stream(llm_messages):
                chunks.append(delta)
                yield _sse_event("token", {"delta": delta})
        except LLMUnavailableError as exc:
            yield _sse_event(
                "error",
                {
                    "detail": str(exc),
                    "diagnostics": meta.model_dump(),
                    "rag_context": rag_context,
                },
            )
            return

        full_answer = "".join(chunks)
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        self.db.update_session_state(
            session_id=session["id"],
            active_make=updated_make,
            vehicle_id=req.vehicle_id,
        )
        saved_turn = self.db.add_turn(
            session_id=session["id"],
            user_content=req.message,
            assistant_content=full_answer,
            user_metadata={"obd_codes": req.obd_codes, "vehicle_id": req.vehicle_id},
            assistant_metadata={
                "diagnostics": meta.model_dump(),
                "model": self.llm.model_name,
                "provider": self.llm.provider_name,
                "latency_ms": latency_ms,
            },
        )
        yield _sse_event(
            "done",
            {
                "session_id": session["id"],
                "message_id": saved_turn["id"],
                "latency_ms": latency_ms,
            },
        )
