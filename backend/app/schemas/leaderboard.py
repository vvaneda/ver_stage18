from datetime import datetime

from pydantic import BaseModel


class LeaderboardEntryPublicResponse(BaseModel):
    user_id: int
    nickname: str
    avatar: str
    rank: int
    score: float
    xp_norm: float
    progress_norm: float
    activity_norm: float


class StudentLeaderboardResponse(BaseModel):
    group_id: int | None
    group_name: str | None
    participants_count: int
    top_limit: int
    top: list[LeaderboardEntryPublicResponse]
    my_position: LeaderboardEntryPublicResponse | None
    encouragement: str
    last_calculated_at: datetime | None


class TeacherLeaderboardResponse(BaseModel):
    group_id: int
    group_name: str
    participants_count: int
    entries: list[LeaderboardEntryPublicResponse]
    last_calculated_at: datetime


class LeaderboardTopResponse(BaseModel):
    group_id: int
    group_name: str
    limit: int
    participants_count: int
    top: list[LeaderboardEntryPublicResponse]
    last_calculated_at: datetime


class StudentPositionResponse(BaseModel):
    group_id: int
    group_name: str
    participant_count: int
    student_position: LeaderboardEntryPublicResponse
    last_calculated_at: datetime
