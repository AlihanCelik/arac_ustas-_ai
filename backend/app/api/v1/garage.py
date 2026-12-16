from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from backend.app.core.security import verify_api_key
from backend.app.schemas.garage import (
    CatalogMakesResponse,
    CatalogModelsResponse,
    VehicleCreate,
    VehicleOut,
    VehicleUpdate,
)

router = APIRouter(prefix="/garage", tags=["Garaj & Araç Kataloğu"], dependencies=[Depends(verify_api_key)])


@router.get("/vehicles", response_model=List[VehicleOut], summary="Garajdaki kayıtlı araçları listele")
async def list_vehicles(request: Request) -> List[VehicleOut]:
    return [VehicleOut(**v) for v in request.app.state.db.list_vehicles()]


@router.post(
    "/vehicles",
    response_model=VehicleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Garaja yeni araç ekle",
)
async def create_vehicle(payload: VehicleCreate, request: Request) -> VehicleOut:
    created = request.app.state.db.create_vehicle(payload.model_dump())
    return VehicleOut(**created)


@router.get("/vehicles/{vehicle_id}", response_model=VehicleOut, summary="Tekil garaj aracını getir")
async def get_vehicle(vehicle_id: str, request: Request) -> VehicleOut:
    row = request.app.state.db.get_vehicle(vehicle_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Araç bulunamadı.")
    return VehicleOut(**row)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut, summary="Garaj aracını güncelle")
async def update_vehicle(vehicle_id: str, payload: VehicleUpdate, request: Request) -> VehicleOut:
    patch = payload.model_dump(exclude_unset=True)
    updated = request.app.state.db.update_vehicle(vehicle_id, patch)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Araç bulunamadı.")
    return VehicleOut(**updated)


@router.delete(
    "/vehicles/{vehicle_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Garaj aracını sil",
)
async def delete_vehicle(vehicle_id: str, request: Request) -> None:
    deleted = request.app.state.db.delete_vehicle(vehicle_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Araç bulunamadı.")


@router.get(
    "/catalog/makes",
    response_model=CatalogMakesResponse,
    summary="30.904 motor kataloğundan marka listesi (mobil seçici için)",
)
async def list_catalog_makes(
    request: Request,
    q: Optional[str] = Query(default=None, description="Opsiyonel marka arama filtresi"),
) -> CatalogMakesResponse:
    makes = request.app.state.rag.list_makes(query=q)
    return CatalogMakesResponse(total=len(makes), makes=makes)


@router.get(
    "/catalog/models",
    response_model=CatalogModelsResponse,
    summary="Seçilen markaya ait model listesi (mobil seçici için)",
)
async def list_catalog_models(
    request: Request,
    make: str = Query(..., min_length=2, description="Marka adı (ör. Volkswagen, Fiat, Renault)"),
    q: Optional[str] = Query(default=None, description="Opsiyonel model arama filtresi"),
) -> CatalogModelsResponse:
    models = request.app.state.rag.list_models(make=make, query=q)
    return CatalogModelsResponse(make=make, total=len(models), models=models)
