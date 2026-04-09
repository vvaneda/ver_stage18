from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class ProfileResponse(BaseModel):
    id: int
    email: str
    role: UserRole
    full_name: str | None
    student_grade: int | None
    teacher_subject: str | None
    admin_note: str | None

    model_config = ConfigDict(from_attributes=True)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    student_grade: int | None = Field(default=None, ge=2, le=4)
    teacher_subject: str | None = Field(default=None, max_length=255)
    admin_note: str | None = Field(default=None, max_length=500)
