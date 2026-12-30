import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request

from sentinelgraph.api.auth_dependencies import require_roles
from sentinelgraph.api.schemas import (
    BatchScoreRequest,
    BatchScoreResponse,
    ScoreResult,
    TransactionInput,
)
from sentinelgraph.models.predictor import ModelNotAvailableError, OutOfOrderEventError

router = APIRouter(prefix="/api/v1", tags=["risk scoring"])


def _score(request: Request, items: list[TransactionInput]) -> list[ScoreResult]:
    if len(items) > request.app.state.settings.max_batch_size:
        raise HTTPException(status_code=413, detail="Batch exceeds configured limit")
    frame = pd.DataFrame([item.model_dump() for item in items])
    try:
        scored = request.app.state.predictor.score(frame)
    except ModelNotAvailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OutOfOrderEventError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return [
        ScoreResult(transaction_id=item.transaction_id, **result)
        for item, result in zip(items, scored, strict=True)
    ]


@router.post(
    "/score",
    response_model=ScoreResult,
    dependencies=[Depends(require_roles("admin", "analyst"))],
)
def score_transaction(item: TransactionInput, request: Request) -> ScoreResult:
    return _score(request, [item])[0]


@router.post(
    "/score/batch",
    response_model=BatchScoreResponse,
    dependencies=[Depends(require_roles("admin", "analyst"))],
)
def score_batch(payload: BatchScoreRequest, request: Request) -> BatchScoreResponse:
    results = _score(request, payload.transactions)
    return BatchScoreResponse(results=results, count=len(results))


@router.get(
    "/model",
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def model_status(request: Request) -> dict:
    predictor = request.app.state.predictor
    return {
        "available": predictor.available,
        "version": predictor.artifact.get("version") if predictor.available else None,
        "metrics": predictor.artifact.get("metrics") if predictor.available else None,
        "drift_monitoring": {
            "available": predictor.drift_monitor_available,
            "method": "population_stability_index",
            "threshold": predictor.drift_threshold,
            "window_size": predictor.drift_window_size,
            "minimum_samples": predictor.drift_min_samples,
        },
    }
