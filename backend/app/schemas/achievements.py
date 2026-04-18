from datetime import date, datetime

from pydantic import BaseModel


class StudentBadgeItem(BaseModel):
    code: str
    title: str
    description: str
    icon: str
    awarded_at: datetime


class StudentAchievementsResponse(BaseModel):
    badges: list[StudentBadgeItem]


class StudentStreakResponse(BaseModel):
    current_streak: int
    longest_streak: int
    last_activity_date: date | None


class StudentBadgePopupResponse(BaseModel):
    items: list[StudentBadgeItem]
