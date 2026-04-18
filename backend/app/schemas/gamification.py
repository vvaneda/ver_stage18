from pydantic import BaseModel


class StudentTaskProgressItem(BaseModel):
    unit_id: str
    task_id: int
    lesson_id: int
    lesson_title: str
    task_title: str
    task_type: str
    status: str
    xp_earned: int
    max_xp: int


class StudentAchievement(BaseModel):
    key: str
    group_key: str | None = None
    level: int | None = None
    title: str
    icon: str
    description: str
    current_value: int | None = None
    target_value: int | None = None
    metric_unit: str | None = None
    unlocked: bool


class StudentGamificationResponse(BaseModel):
    total_tasks: int
    completed_tasks: int
    progress_percent: int
    level: int
    total_xp: int
    spent_xp: int
    available_xp: int
    effective_xp: int
    current_level_xp: int
    next_level_xp: int
    tasks: list[StudentTaskProgressItem]
    achievements: list[StudentAchievement]
    motivational_message: str
