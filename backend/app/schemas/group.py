from pydantic import BaseModel, ConfigDict, Field


class GroupCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class GroupJoinRequest(BaseModel):
    join_code: str = Field(min_length=4, max_length=16)


class TeacherGroupResponse(BaseModel):
    id: int
    name: str
    join_code: str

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
