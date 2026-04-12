from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.scratch_submission import ScratchSubmissionResult, ScratchSubmissionStatus


class ScratchProjectSaveRequest(BaseModel):
    project_json: dict[str, Any]

    @field_validator("project_json")
    @classmethod
    def validate_project_json(cls, value: dict[str, Any]) -> dict[str, Any]:
        targets = value.get("targets")
        meta = value.get("meta")
        if not isinstance(targets, list):
            raise ValueError("project_json.targets must be a list")
        if not isinstance(meta, dict):
            raise ValueError("project_json.meta must be an object")
        return value


class ScratchProjectResponse(BaseModel):
    lesson_id: int
    lesson_step_id: int
    student_id: int
    source: str
    project_json: dict[str, Any]
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ScratchSubmissionCreateRequest(BaseModel):
    project_json: dict[str, Any]

    @field_validator("project_json")
    @classmethod
    def validate_project_json(cls, value: dict[str, Any]) -> dict[str, Any]:
        targets = value.get("targets")
        meta = value.get("meta")
        if not isinstance(targets, list):
            raise ValueError("project_json.targets must be a list")
        if not isinstance(meta, dict):
            raise ValueError("project_json.meta must be an object")
        return value


class ScratchValidationSummary(BaseModel):
    passed: bool
    errors: list[str] = Field(default_factory=list)
    required_blocks: list[str] = Field(default_factory=list)
    required_events: list[str] = Field(default_factory=list)
    require_loop: bool = False
    found_blocks: list[str] = Field(default_factory=list)


class ScratchSubmissionResponse(BaseModel):
    id: int
    user_id: int
    task_id: int
    status: ScratchSubmissionStatus
    result: ScratchSubmissionResult | None
    feedback: str | None
    score: int | None = None
    reviewed_by_id: int | None = None
    reviewed_at: datetime | None = None
    attempt_number: int | None = None
    created_at: datetime
    validation: ScratchValidationSummary | None = None

    model_config = ConfigDict(from_attributes=True)


class ScratchSubmissionTeacherListItem(BaseModel):
    id: int
    attempt_number: int
    user_id: int
    student_name: str
    group_id: int | None
    group_name: str | None
    lesson_id: int
    lesson_title: str
    task_id: int
    task_title: str
    status: ScratchSubmissionStatus
    result: ScratchSubmissionResult | None
    score: int | None
    created_at: datetime
    reviewed_at: datetime | None = None


class ScratchSubmissionTeacherDetailResponse(BaseModel):
    id: int
    attempt_number: int
    user_id: int
    student_name: str
    student_email: str
    group_id: int | None
    group_name: str | None
    lesson_id: int
    lesson_title: str
    task_id: int
    task_title: str
    task_content: str | None = None
    task_type: str | None
    status: ScratchSubmissionStatus
    result: ScratchSubmissionResult | None
    score: int | None
    feedback: str | None
    reviewed_by_id: int | None
    reviewed_by_name: str | None
    project_data: dict[str, Any]
    created_at: datetime
    reviewed_at: datetime | None


class ScratchSubmissionReviewRequest(BaseModel):
    result: ScratchSubmissionResult
    score: int | None = Field(default=None, ge=0, le=100)
    feedback: str | None = Field(default=None, max_length=5000)


class ScratchSubmissionHistoryResponse(BaseModel):
    task_id: int
    user_id: int
    attempts: list[ScratchSubmissionResponse]
