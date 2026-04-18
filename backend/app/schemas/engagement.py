from datetime import date, datetime

from pydantic import BaseModel, Field


class EngagementComponentsResponse(BaseModel):
    b: float
    c: float
    e: float
    b1: float
    b2: float
    b3: float
    c1: float
    c2: float
    c3: float
    e1: float
    e2: float
    e3: float


class EngagementTrendPointResponse(BaseModel):
    window_start: date
    window_end: date
    computed_at: datetime
    m_f: float
    category: str


class GroupStudentEngagementResponse(BaseModel):
    student_id: int
    student_name: str | None
    student_email: str
    progress_percent: int
    m_f: float
    m_lin: float
    category: str
    risk_level: str
    risk_flags: list[str]


class GroupEngagementDashboardResponse(BaseModel):
    group_id: int
    group_name: str
    window_days: int
    students_count: int
    average_m_f: float
    high_risk_students: int
    students: list[GroupStudentEngagementResponse]


class StudentRecentSubmissionResponse(BaseModel):
    submission_id: int
    task_id: int
    lesson_id: int
    status: str
    result: str | None
    score: int | None
    created_at: datetime


class StudentRecentQuizAttemptResponse(BaseModel):
    attempt_id: int
    lesson_id: int
    quiz_id: int
    is_correct: bool
    attempt_number: int
    created_at: datetime


class StudentEngagementCardResponse(BaseModel):
    student_id: int
    student_name: str | None
    student_email: str
    group_id: int
    group_name: str
    progress_percent: int
    m_f: float
    m_lin: float
    category: str
    category_label: str
    components: EngagementComponentsResponse
    risk_level: str
    risk_flags: list[str]
    interpretation: list[str] = Field(default_factory=list)
    trend: list[EngagementTrendPointResponse]
    recent_submissions: list[StudentRecentSubmissionResponse]
    recent_quiz_attempts: list[StudentRecentQuizAttemptResponse]
