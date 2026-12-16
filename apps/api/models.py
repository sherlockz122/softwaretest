from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from apps.api.auth import current_user
from packages.modeling.service import ModelService

router = APIRouter(prefix="/api/v1", tags=["models"])


class CleaningBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deduplicate: bool = True
    missing_policy: Literal["drop"] = "drop"
    outlier_percentile: float | None = Field(default=None, gt=0, lt=50)


class SelectorBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    algorithm: Literal["none", "correlation", "selectkbest_f", "selectkbest_mi", "rfe"] = "none"
    k: int | None = Field(default=None, ge=2, le=12)
    correlation_threshold: float | None = Field(default=None, gt=0, le=1)


class ModelBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: UUID
    plugin: Literal["lr", "rf"]
    params: dict = Field(default_factory=dict)
    seed: int = Field(default=42, strict=True, ge=0, le=2**31 - 1)
    features: list[str] | None = None
    forms: dict[str, Literal["raw", "log1p", "standardize"]] | None = None
    cleaning: CleaningBody | None = None
    selector: SelectorBody | None = None
    reuse_from: UUID | None = None
    reuse_policy: Literal["auto"] | None = None


def service(request):
    return ModelService(request.app.state.settings, request.app.state.connections)


@router.post("/model-runs", status_code=202)
def create(
    body: ModelBody,
    request: Request,
    user=Depends(current_user),
    key: str = Header(alias="Idempotency-Key"),
):
    payload = body.model_dump() | {"dataset_id": str(body.dataset_id)}
    if payload.get("reuse_from") is not None:
        payload["reuse_from"] = str(payload["reuse_from"])
    return service(request).create(user, key, payload, request.state.request_id)


@router.get("/model-pool")
def pool_listing(
    request: Request,
    user=Depends(current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return service(request).pool_list(page, page_size)


@router.post("/model-runs/{run_id:uuid}/pool", status_code=201)
def pool_add(run_id: UUID, request: Request, user=Depends(current_user)):
    return service(request).pool_add(user, str(run_id))


@router.delete("/model-pool/{entry_id:uuid}")
def pool_remove(entry_id: UUID, request: Request, user=Depends(current_user)):
    return service(request).pool_remove(user, str(entry_id))


@router.get("/model-runs/{run_id:uuid}")
def detail(
    run_id: UUID,
    request: Request,
    user=Depends(current_user),
    artifact: Literal["model.skops", "report.json", "probabilities.csv"] | None = None,
):
    if artifact:
        path = service(request).download(str(run_id), artifact)
        return FileResponse(
            path, filename=f"{run_id}-{artifact}", headers={"Cache-Control": "no-store"}
        )
    return service(request).detail(str(run_id))


@router.get("/model-runs/{run_id:uuid}/risk-items")
def risk_items(
    run_id: UUID,
    request: Request,
    user=Depends(current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    partition: list[Literal["train", "validation", "test"]] | None = Query(default=None),
):
    return service(request).risk_items(str(run_id), page, page_size, partition)


@router.get("/models")
def listing(
    request: Request,
    user=Depends(current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return service(request).listing(page, page_size)


@router.post("/model-runs/{run_id:uuid}/publish")
def publish(run_id: UUID, request: Request, user=Depends(current_user)):
    return service(request).release(user, str(run_id))


@router.get("/model-runs/{run_id:uuid}/evaluation")
def evaluation(run_id: UUID, request: Request, user=Depends(current_user)):
    return service(request).evaluation(str(run_id))


@router.get("/model-runs/{run_id:uuid}/consistency")
def consistency(
    run_id: UUID,
    other: UUID,
    request: Request,
    user=Depends(current_user),
):
    return service(request).consistency(str(run_id), str(other))
