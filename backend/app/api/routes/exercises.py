from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.deps import get_current_user

router = APIRouter()


class ExerciseEvaluateRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=100_000)


def _service(request: Request):
    return request.app.state.exercise_service


def _owner(user: dict = Depends(get_current_user)) -> str:
    return user["id"]


@router.get("/api/exercises")
def list_exercises(request: Request, owner_id: str = Depends(_owner)) -> list[dict]:
    return _service(request).list_exercises(request.app.state.metadata.progress(owner_id=owner_id))


@router.get("/api/exercises/{exercise_id}")
def get_exercise(exercise_id: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return _service(request).get_exercise(exercise_id, request.app.state.metadata.progress(owner_id=owner_id), owner_id=owner_id)


@router.post("/api/exercises/{exercise_id}/evaluate")
def evaluate_exercise(exercise_id: str, payload: ExerciseEvaluateRequest, request: Request, owner_id: str = Depends(_owner)) -> dict:
    result = _service(request).evaluate(exercise_id, payload.sql, owner_id=owner_id)
    request.app.state.metadata.record_exercise_attempt(exercise_id, bool(result.get("passed")), owner_id=owner_id)
    return result


@router.get("/api/exercises/{exercise_id}/solution")
def solution(exercise_id: str, request: Request, owner_id: str = Depends(_owner)) -> dict:
    return _service(request).reveal_solution(exercise_id)


@router.delete("/api/exercises/progress")
def reset_progress(request: Request, owner_id: str = Depends(_owner)) -> dict:
    request.app.state.metadata.reset_exercise_progress(owner_id=owner_id)
    return {"reset": True}
