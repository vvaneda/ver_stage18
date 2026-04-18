import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.auth import router as auth_router
from app.api.routes.achievements import router as achievements_router
from app.api.routes.cabinet import router as cabinet_router
from app.api.routes.courses import router as courses_router
from app.api.routes.groups import router as groups_router
from app.api.routes.health import router as health_router
from app.api.routes.lessons import router as lessons_router
from app.api.routes.leaderboards import router as leaderboards_router
from app.api.routes.profile import router as profile_router
from app.api.routes.scratch_projects import router as scratch_projects_router
from app.api.routes.scratch_submissions import router as scratch_submissions_router
from app.api.routes.shop import router as shop_router
from app.api.routes.teacher_analytics import router as teacher_analytics_router

app = FastAPI(title="Scratch Learning Platform API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(achievements_router)
app.include_router(profile_router)
app.include_router(cabinet_router)
app.include_router(groups_router)
app.include_router(courses_router)
app.include_router(lessons_router)
app.include_router(leaderboards_router)
app.include_router(scratch_projects_router)
app.include_router(scratch_submissions_router)
app.include_router(shop_router)
app.include_router(teacher_analytics_router)

media_dir = Path(os.getenv("MEDIA_ROOT", "./uploads")).resolve()
media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=media_dir), name="media")
