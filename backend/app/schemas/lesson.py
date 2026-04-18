from pydantic import BaseModel, ConfigDict, Field

from app.models.course import LessonProgressStatus, MediaSize, ScratchTaskType, StepBlockType


class ScratchValidationRules(BaseModel):
    required_blocks: list[str] = Field(default_factory=list, max_length=100)
    required_events: list[str] = Field(default_factory=list, max_length=20)
    require_loop: bool = False


class LessonStepCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    block_type: StepBlockType = StepBlockType.TEXT
    content: str = Field(min_length=1, max_length=10000)
    scratch_task_type: ScratchTaskType | None = None
    scratch_rules: ScratchValidationRules | None = None
    media_url: str | None = Field(default=None, max_length=2048)
    media_size: MediaSize = MediaSize.MEDIUM
    order: int = Field(default=0, ge=0)


class LessonStepUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    block_type: StepBlockType | None = None
    content: str | None = Field(default=None, min_length=1, max_length=10000)
    scratch_task_type: ScratchTaskType | None = None
    scratch_rules: ScratchValidationRules | None = None
    media_url: str | None = Field(default=None, max_length=2048)
    media_size: MediaSize | None = None
    order: int | None = Field(default=None, ge=0)


class LessonStepResponse(BaseModel):
    id: int
    lesson_id: int
    title: str | None
    block_type: StepBlockType
    content: str
    scratch_task_type: ScratchTaskType | None
    scratch_rules: ScratchValidationRules | None
    media_url: str | None
    media_size: MediaSize
    order: int

    model_config = ConfigDict(from_attributes=True)


class LessonLearnResponse(BaseModel):
    lesson_id: int
    lesson_title: str
    total_steps: int
    total_items: int
    status: str
    current_step_index: int
    completed_steps_count: int
    completed_items_count: int
    total_quizzes: int
    completed_quizzes_count: int
    progress_percent: int
    task_progress_percent: int
    current_item_type: str | None
    current_item_id: int | None = None
    current_step: LessonStepResponse | None
    current_quiz: "LessonQuizStudentResponse | None" = None
    steps: list[LessonStepResponse]


class LessonProgressResponse(BaseModel):
    lesson_id: int
    status: LessonProgressStatus
    current_step_index: int
    completed_steps_count: int
    completed_quizzes_count: int
    progress_percent: int
    total_steps: int
    total_quizzes: int
    completed: bool


class LessonGoToStepRequest(BaseModel):
    step_index: int = Field(ge=0)


class LessonMetaResponse(BaseModel):
    id: int
    title: str


class QuizOptionCreateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    is_correct: bool = False
    order: int = Field(default=0, ge=0)


class LessonQuizCreateRequest(BaseModel):
    question: str = Field(min_length=1, max_length=10000)
    hint: str | None = Field(default=None, max_length=10000)
    image_url: str | None = Field(default=None, max_length=2048)
    order: int = Field(default=0, ge=0)
    options: list[QuizOptionCreateRequest] = Field(min_length=2, max_length=10)


class LessonQuizUpdateRequest(BaseModel):
    question: str | None = Field(default=None, min_length=1, max_length=10000)
    hint: str | None = Field(default=None, max_length=10000)
    image_url: str | None = Field(default=None, max_length=2048)
    order: int | None = Field(default=None, ge=0)
    options: list[QuizOptionCreateRequest] | None = Field(default=None, min_length=2, max_length=10)


class QuizOptionTeacherResponse(BaseModel):
    id: int
    text: str
    is_correct: bool
    order: int

    model_config = ConfigDict(from_attributes=True)


class LessonQuizTeacherResponse(BaseModel):
    id: int
    lesson_id: int
    question: str
    hint: str | None
    image_url: str | None
    order: int
    options: list[QuizOptionTeacherResponse]


class QuizOptionStudentResponse(BaseModel):
    id: int
    text: str
    order: int

    model_config = ConfigDict(from_attributes=True)


class LessonQuizStudentResponse(BaseModel):
    id: int
    lesson_id: int
    question: str
    hint: str | None
    image_url: str | None
    order: int
    options: list[QuizOptionStudentResponse]
    attempts_count: int
    passed: bool
    last_result: str | None
    last_selected_option_id: int | None
    last_selected_option_ids: list[int] = Field(default_factory=list)
    correct_option_id: int | None
    correct_option_ids: list[int] | None = None


class LessonQuizSubmitRequest(BaseModel):
    selected_option_id: int | None = None
    selected_option_ids: list[int] = Field(default_factory=list, max_length=10)


class LessonQuizSubmitResponse(BaseModel):
    quiz_id: int
    correct: bool
    attempt_number: int
    attempts_count: int
    passed: bool
    message: str
    hint: str | None
    lesson_progress: LessonProgressResponse


LessonLearnResponse.model_rebuild()
