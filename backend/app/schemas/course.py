from pydantic import BaseModel, ConfigDict, Field

from app.models.course import ContentStatus


class CourseCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    banner_url: str | None = Field(default=None, max_length=2048)
    status: ContentStatus = ContentStatus.DRAFT


class CourseUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    banner_url: str | None = Field(default=None, max_length=2048)
    status: ContentStatus | None = None


class ModuleCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    order: int = Field(default=0, ge=0)
    status: ContentStatus = ContentStatus.DRAFT


class ModuleUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    order: int | None = Field(default=None, ge=0)
    status: ContentStatus | None = None


class LessonCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    order: int = Field(default=0, ge=0)
    status: ContentStatus = ContentStatus.DRAFT


class LessonUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    order: int | None = Field(default=None, ge=0)
    status: ContentStatus | None = None


class LessonResponse(BaseModel):
    id: int
    title: str
    description: str | None
    order: int
    status: ContentStatus
    completed_steps_count: int | None = None
    total_steps: int | None = None
    is_completed: bool | None = None
    is_unlocked: bool | None = None
    progress_percent: int | None = None

    model_config = ConfigDict(from_attributes=True)


class ModuleResponse(BaseModel):
    id: int
    title: str
    description: str | None
    order: int
    status: ContentStatus
    lessons: list[LessonResponse]

    model_config = ConfigDict(from_attributes=True)


class CourseResponse(BaseModel):
    id: int
    title: str
    description: str | None
    banner_url: str | None = None
    status: ContentStatus
    author_id: int

    model_config = ConfigDict(from_attributes=True)


class CourseStructureResponse(CourseResponse):
    progress_percent: int | None = None
    completed_lessons_count: int | None = None
    total_lessons_count: int | None = None
    modules: list[ModuleResponse]
