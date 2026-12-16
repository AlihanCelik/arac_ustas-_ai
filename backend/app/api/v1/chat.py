from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse

from backend.app.core.security import verify_api_key
from backend.app.schemas.chat import (
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    SessionDetailOut,
    SessionSummaryOut,
)

router = APIRouter(tags=["Sohbet & Teşhis"], dependencies=[Depends(verify_api_key)])


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="RAG + Fine-Tuned LLM ile yapılandırılmış otomotiv teşhis yanıtı al",
)
async def chat_complete(payload: ChatRequest, request: Request) -> ChatResponse:
    return await request.app.state.chat_service.chat(payload)


@router.post(
    "/chat/stream",
    summary="SSE (Server-Sent Events) canlı akışlı teşhis (önce anında meta/acil durum, sonra token akışı)",
    responses={
        200: {
            "content": {"text/event-stream": {}},
            "description": "event: meta -> event: token -> event: done akışı",
        }
    },
)
async def chat_stream(payload: ChatRequest, request: Request) -> StreamingResponse:
    # Oturum/araç doğrulamasını akış başlamadan yapabilmek için ilk generator adımını hazırla
    chat_service = request.app.state.chat_service
    if payload.vehicle_id and not request.app.state.db.get_vehicle(payload.vehicle_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Garaj aracı bulunamadı: {payload.vehicle_id}",
        )
    if payload.session_id and not request.app.state.db.get_session(payload.session_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sohbet oturumu bulunamadı: {payload.session_id}",
        )

    return StreamingResponse(
        chat_service.chat_stream(payload),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/sessions",
    response_model=List[SessionSummaryOut],
    summary="Kayıtlı sohbet oturumlarını listele",
)
async def list_sessions(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
) -> List[SessionSummaryOut]:
    rows = request.app.state.db.list_sessions(limit=limit)
    return [SessionSummaryOut(**r) for r in rows]


@router.get(
    "/sessions/{session_id}",
    response_model=SessionDetailOut,
    summary="Tekil sohbet oturumu ve tüm mesaj geçmişini getir",
)
async def get_session(session_id: str, request: Request) -> SessionDetailOut:
    db = request.app.state.db
    session = db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sohbet oturumu bulunamadı.")
    messages = [ChatMessageOut(**m) for m in db.list_messages(session_id)]
    return SessionDetailOut(**session, messages=messages)


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sohbet oturumunu ve mesajlarını sil",
)
async def delete_session(session_id: str, request: Request) -> None:
    deleted = request.app.state.db.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sohbet oturumu bulunamadı.")
