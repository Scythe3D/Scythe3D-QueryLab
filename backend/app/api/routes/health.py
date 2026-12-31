from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse

from app.core import metrics
from app.services.maintenance import storage_report

router = APIRouter()


def _started_at(request: Request) -> float:
    return request.app.state.started_at


@router.get("/api/health")
def health(request: Request) -> dict:
    settings = request.app.state.settings
    storage = storage_report(settings, request.app.state.metadata)
    return {
        "status": "ok",
        "application": "QueryLab",
        "version": "1.0.0",
        "uptime_seconds": round(metrics.uptime_seconds(), 1),
        "data_bytes": storage["data_bytes"],
    }


@router.get("/api/health/deep")
def health_deep(request: Request) -> dict:
    settings = request.app.state.settings
    checks = {"database": "ok"}
    try:
        request.app.state.metadata.list_databases(("user",), owner_id=None)
    except Exception:
        checks["database"] = "error"
    storage = storage_report(settings, request.app.state.metadata)
    status = "ok" if all(value == "ok" for value in checks.values()) else "degraded"
    return {
        "status": status,
        "service": "QueryLab",
        "version": "1.0.0",
        "uptime_seconds": round(metrics.uptime_seconds(), 1),
        "checks": checks,
        "storage": storage,
    }


@router.get("/api/metrics", response_class=PlainTextResponse)
def prometheus_metrics(request: Request) -> str:
    settings = request.app.state.settings
    storage = storage_report(settings, request.app.state.metadata)
    gauges = {
        "querylab_storage_data_bytes": float(storage["data_bytes"]),
        "querylab_storage_temp_bytes": float(storage["temp_bytes"]),
        "querylab_databases_user_total": float(storage["databases"]["user"]),
        "querylab_databases_sample_total": float(storage["databases"]["sample"]),
        "querylab_databases_exercise_total": float(storage["databases"]["exercise"]),
    }
    return metrics.render_prometheus(gauges)
