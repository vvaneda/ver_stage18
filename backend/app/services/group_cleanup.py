from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.badge import UserBadge
from app.models.course import CourseProgress, LessonProgress, TaskProgress, LessonQuizAttempt
from app.models.engagement import EngagementEvent, EngagementSnapshot
from app.models.leaderboard import LeaderboardEntry
from app.models.scratch_project import ScratchProject
from app.models.scratch_submission import ScratchSubmission
from app.models.shop import UserItem, XpTransaction
from app.models.student_quiz_reward import StudentQuizReward
from app.models.student_task_reward import StudentTaskReward
from app.models.user import User


def clear_student_group_bound_data(db: Session, student: User) -> None:
    # Ученика удаляют из группы: чистим связанные учебные/геймификационные артефакты,
    # чтобы он не отображался в рейтингах и не переносил достижения в новую группу.
    db.execute(delete(CourseProgress).where(CourseProgress.student_id == student.id))
    db.execute(delete(LessonProgress).where(LessonProgress.student_id == student.id))
    db.execute(delete(TaskProgress).where(TaskProgress.student_id == student.id))
    db.execute(delete(LessonQuizAttempt).where(LessonQuizAttempt.student_id == student.id))

    db.execute(delete(ScratchProject).where(ScratchProject.student_id == student.id))
    db.execute(delete(ScratchSubmission).where(ScratchSubmission.user_id == student.id))

    db.execute(delete(StudentTaskReward).where(StudentTaskReward.user_id == student.id))
    db.execute(delete(StudentQuizReward).where(StudentQuizReward.user_id == student.id))
    db.execute(delete(UserBadge).where(UserBadge.user_id == student.id))

    db.execute(delete(UserItem).where(UserItem.user_id == student.id))
    db.execute(delete(XpTransaction).where(XpTransaction.user_id == student.id))

    db.execute(delete(EngagementEvent).where(EngagementEvent.user_id == student.id))
    db.execute(delete(EngagementSnapshot).where(EngagementSnapshot.user_id == student.id))
    db.execute(delete(LeaderboardEntry).where(LeaderboardEntry.user_id == student.id))

    student.level = 1
    student.current_xp = 0
    student.xp_total = 0
    student.current_streak = 0
    student.longest_streak = 0
    student.last_activity_date = None
    student.group_id = None
    db.add(student)
