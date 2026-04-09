from pydantic import BaseModel, ConfigDict, Field

from app.models.course import LessonProgressStatus, MediaSize, StepBlockType


class LessonStepCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    block_type: StepBlockType = StepBlockType.TEXT
    content: str = Field(min_length=1, max_length=10000)
    media_url: str | None = Field(default=None, max_length=2048)
    media_size: MediaSize = MediaSize.MEDIUM
    order: int = Field(default=0, ge=0)


class LessonStepUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    block_type: StepBlockType | None = None
    content: str | None = Field(default=None, min_length=1, max_length=10000)
    media_url: str | None = Field(default=None, max_length=2048)
    media_size: MediaSize | None = None
    order: int | None = Field(default=None, ge=0)


class LessonStepResponse(BaseModel):
    id: int
    lesson_id: int
    title: str | None
    block_type: StepBlockType
    content: str
    media_url: str | None
    media_size: MediaSize
    order: int

    model_config = ConfigDict(from_attributes=True)


class LessonLearnResponse(BaseModel):
    lesson_id: int
    lesson_title: str
    total_steps: int
    status: str
    current_step_index: int
    completed_steps_count: int
    current_step: LessonStepResponse | None
    steps: list[LessonStepResponse]


class LessonProgressResponse(BaseModel):
    lesson_id: int
    status: LessonProgressStatus
    current_step_index: int
    completed_steps_count: int
    total_steps: int
    completed: bool


class LessonGoToStepRequest(BaseModel):
    step_index: int = Field(ge=0)


class LessonMetaResponse(BaseModel):
    id: int
    title: str
