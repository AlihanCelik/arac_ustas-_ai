from __future__ import annotations

import asyncio
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from backend.app.core.security import verify_api_key
from backend.app.schemas.obd import (
    OBDAnalyzeRequest,
    OBDAnalyzeResponse,
    OBDCodeDetail,
    OBDScanRecord,
)
from backend.app.services.llm_service import LLMUnavailableError

router = APIRouter(prefix="/obd", tags=["OBD-II & ELM327 Analizi"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/scans",
    response_model=List[OBDScanRecord],
    summary="Kaydedilmiş ELM327 / OBD-II tarama geçmişini listele",
)
async def list_obd_scans(
    request: Request,
    vehicle_id: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
) -> List[OBDScanRecord]:
    rows = request.app.state.db.list_obd_scans(vehicle_id=vehicle_id, limit=limit)
    return [OBDScanRecord(**r) for r in rows]


@router.get(
    "/{code}",
    response_model=OBDCodeDetail,
    summary="Tekil OBD-II kodunun kesin SAE J2012 + Türkçe tanımını getir",
)
async def get_obd_code(code: str, request: Request) -> OBDCodeDetail:
    detail = request.app.state.rag.lookup_obd(code)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"OBD-II kodu bilgi bankasında bulunamadı: {code.upper()}",
        )
    return detail


@router.post(
    "/analyze",
    response_model=OBDAnalyzeResponse,
    summary="ELM327 çoklu OBD-II + canlı PID taramasını analiz et ve kaydet",
)
async def analyze_obd(payload: OBDAnalyzeRequest, request: Request) -> OBDAnalyzeResponse:
    if not payload.codes and not payload.live_pids and not payload.symptom_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Analiz için en az bir OBD kodu, canlı PID verisi veya belirti metni gerekli.",
        )

    db = request.app.state.db
    rag = request.app.state.rag
    llm = request.app.state.llm

    vehicle = None
    if payload.vehicle_id:
        vehicle = db.get_vehicle(payload.vehicle_id)
        if not vehicle:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Garaj aracı bulunamadı: {payload.vehicle_id}",
            )

    analysis = await asyncio.to_thread(
        rag.analyze_obd_scan,
        payload.codes,
        vehicle,
        payload.vehicle_text,
        payload.symptom_text,
        payload.live_pids,
    )
    meta = analysis["meta"]

    ai_explanation = None
    if payload.include_ai_explanation:
        messages = [
            {"role": "system", "content": rag.system_prompt},
            {
                "role": "user",
                "content": (
                    f"DOĞRULANMIŞ BİLGİ BANKASI BAĞLAMI:\n{analysis['rag_context']}\n\n"
                    f"KULLANICI SORUSU:\n{analysis['query']}"
                ),
            },
        ]
        try:
            ai_explanation = await llm.generate(messages)
        except LLMUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "message": str(exc),
                    "diagnostics": meta.model_dump(),
                    "rag_context": analysis["rag_context"],
                },
            ) from exc

    scan_id = None
    if payload.save_scan:
        saved = db.create_obd_scan(
            codes=[c.code for c in analysis["codes_found"]] + analysis["unknown_codes"],
            emergency_level=meta.emergency_level,
            can_drive=meta.can_drive,
            fuel_mismatch=meta.fuel_mismatch,
            summary={
                "matched_vehicle": meta.matched_vehicle,
                "matched_engine_family": meta.matched_engine_family,
                "correlations": analysis["correlations"],
                "pid_findings": analysis["pid_findings"],
            },
            vehicle_id=payload.vehicle_id,
            live_pids=payload.live_pids.model_dump(exclude_none=True) if payload.live_pids else None,
        )
        scan_id = saved["id"]

    return OBDAnalyzeResponse(
        scan_id=scan_id,
        codes_found=analysis["codes_found"],
        unknown_codes=analysis["unknown_codes"],
        correlations=analysis["correlations"],
        pid_findings=analysis["pid_findings"],
        emergency_level=meta.emergency_level,
        can_drive=meta.can_drive,
        fuel_mismatch=meta.fuel_mismatch,
        matched_vehicle=meta.matched_vehicle,
        matched_engine_family=meta.matched_engine_family,
        rag_context=analysis["rag_context"],
        ai_explanation=ai_explanation,
    )
