from pydantic import BaseModel, ConfigDict, Field


class GroupCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class GroupJoinRequest(BaseModel):
    join_code: str = Field(min_length=4, max_length=16)


class TeacherGroupResponse(BaseModel):
    id: int
    name: str
    join_code: str
    assigned_course_id: int | None = None
    assigned_course_title: str | None = None
    assigned_course_banner_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class StudentInGroupResponse(BaseModel):
    id: int
    email: str
    full_name: str | None
    student_grade: int | None

    model_config = ConfigDict(from_attributes=True)


class GroupWithMembersResponse(BaseModel):
    id: int
    name: str
    join_code: str
    students: list[StudentInGroupResponse]


class StudentGroupInfoResponse(BaseModel):
    group: TeacherGroupResponse | None


class GroupAssignCourseRequest(BaseModel):
    course_id: int | None = Field(default=None, ge=1)


class GroupStudentCourseProgressResponse(BaseModel):
    course_id: int
    course_title: str
    progress_percent: int
    completed_lessons_count: int
    total_lessons_count: int


class GroupStudentProgressResponse(BaseModel):
    student_id: int
    student_email: str
    student_name: str | None
    average_progress_percent: int
    courses: list[GroupStudentCourseProgressResponse]


class GroupProgressSummaryResponse(BaseModel):
    group_id: int
    group_name: str
    students_count: int
    group_average_progress_percent: int
    students: list[GroupStudentProgressResponse]
