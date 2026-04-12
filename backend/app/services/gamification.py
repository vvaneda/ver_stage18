from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.course import (
    ContentStatus,
    CourseModule,
    Lesson,
    LessonQuiz,
    LessonStep,
    ScratchTaskType,
    StepBlockType,
    TaskProgress,
    TaskProgressStatus,
)
from app.models.student_quiz_reward import StudentQuizReward
from app.models.scratch_submission import ScratchSubmission, ScratchSubmissionResult, ScratchSubmissionStatus
from app.models.student_task_reward import StudentTaskReward
from app.models.user import User

MAX_LEVEL = 10
XP_PER_LEVEL = 100
MAX_XP = XP_PER_LEVEL * MAX_LEVEL
CONTENT_STEP_XP = 10
QUIZ_STEP_XP = 20


@dataclass
class LevelState:
    level: int
    total_xp: int
    current_level_xp: int
    next_level_xp: int


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


def level_state_from_xp(total_xp: int) -> LevelState:
    safe_xp = _clamp(int(total_xp), 0, MAX_XP)
    level = min(MAX_LEVEL, safe_xp // XP_PER_LEVEL + 1)

    if level >= MAX_LEVEL:
        return LevelState(
            level=MAX_LEVEL,
            total_xp=safe_xp,
            current_level_xp=XP_PER_LEVEL,
            next_level_xp=XP_PER_LEVEL,
        )

    base = (level - 1) * XP_PER_LEVEL
    return LevelState(
        level=level,
        total_xp=safe_xp,
        current_level_xp=safe_xp - base,
        next_level_xp=XP_PER_LEVEL,
    )


def child_status_label(submission: ScratchSubmission | None) -> str:
    if submission is None:
        return "не начато"

    if submission.status == ScratchSubmissionStatus.DRAFT:
        return "в процессе"

    if submission.status == ScratchSubmissionStatus.SUBMITTED:
        return "проверяется"

    if submission.result == ScratchSubmissionResult.PASS:
        return "выполнено"

    if submission.result in (ScratchSubmissionResult.FAIL, ScratchSubmissionResult.NEEDS_REVIEW):
        return "попробуй еще"

    return "в процессе"


def _structural_target_xp(result: ScratchSubmissionResult | None, attempt_number: int) -> int:
    if result != ScratchSubmissionResult.PASS:
        return 0

    base_xp = 60
    if attempt_number <= 1:
        bonus_xp = 40
    elif attempt_number == 2:
        bonus_xp = 25
    elif attempt_number == 3:
        bonus_xp = 15
    else:
        bonus_xp = 10
    return base_xp + bonus_xp


def _creative_target_xp(result: ScratchSubmissionResult | None, score: int | None) -> int:
    if result not in (
        ScratchSubmissionResult.PASS,
        ScratchSubmissionResult.FAIL,
        ScratchSubmissionResult.NEEDS_REVIEW,
    ):
        return 0
    return _clamp(int(score or 0), 0, 100)


def target_xp_for_submission(
    submission: ScratchSubmission,
    task_type: ScratchTaskType | None,
    attempt_number: int,
) -> int:
    if task_type == ScratchTaskType.STRUCTURAL:
        return _structural_target_xp(submission.result, attempt_number)

    if submission.status != ScratchSubmissionStatus.CHECKED:
        return 0

    return _creative_target_xp(submission.result, submission.score)


def apply_submission_xp(
    db: Session,
    submission: ScratchSubmission,
    task_type: ScratchTaskType | None,
    attempt_number: int,
) -> int:
    target_xp = target_xp_for_submission(submission, task_type, attempt_number)

    reward = db.scalar(
        select(StudentTaskReward).where(
            StudentTaskReward.user_id == submission.user_id,
            StudentTaskReward.task_id == submission.task_id,
        )
    )

    if reward is None:
        reward = StudentTaskReward(user_id=submission.user_id, task_id=submission.task_id, xp_awarded=0)

    current_xp = int(reward.xp_awarded or 0)
    delta = max(0, target_xp - current_xp)
    if delta == 0:
        return 0

    reward.xp_awarded = target_xp

    user = db.get(User, submission.user_id)
    if user is not None:
        user.xp_total = _clamp(int(user.xp_total or 0) + delta, 0, MAX_XP)
        db.add(user)

    db.add(reward)
    return delta


def apply_content_step_xp(db: Session, user_id: int, step_id: int) -> int:
    reward = db.scalar(
        select(StudentTaskReward).where(
            StudentTaskReward.user_id == user_id,
            StudentTaskReward.task_id == step_id,
        )
    )
    if reward is None:
        reward = StudentTaskReward(user_id=user_id, task_id=step_id, xp_awarded=0)

    current_xp = int(reward.xp_awarded or 0)
    delta = max(0, CONTENT_STEP_XP - current_xp)
    if delta == 0:
        return 0

    reward.xp_awarded = CONTENT_STEP_XP
    user = db.get(User, user_id)
    if user is not None:
        user.xp_total = _clamp(int(user.xp_total or 0) + delta, 0, MAX_XP)
        db.add(user)
    db.add(reward)
    return delta


def apply_quiz_xp(db: Session, user_id: int, quiz_id: int) -> int:
    reward = db.scalar(
        select(StudentQuizReward).where(
            StudentQuizReward.user_id == user_id,
            StudentQuizReward.quiz_id == quiz_id,
        )
    )
    if reward is None:
        reward = StudentQuizReward(user_id=user_id, quiz_id=quiz_id, xp_awarded=0)

    current_xp = int(reward.xp_awarded or 0)
    delta = max(0, QUIZ_STEP_XP - current_xp)
    if delta == 0:
        return 0

    reward.xp_awarded = QUIZ_STEP_XP
    user = db.get(User, user_id)
    if user is not None:
        user.xp_total = _clamp(int(user.xp_total or 0) + delta, 0, MAX_XP)
        db.add(user)
    db.add(reward)
    return delta


def calculate_course_unit_progress(db: Session, user_id: int, course_id: int) -> tuple[int, int, int]:
    lesson_ids = [
        lesson_id
        for (lesson_id,) in db.execute(
            select(Lesson.id)
            .join(CourseModule, CourseModule.id == Lesson.module_id)
            .where(
                CourseModule.course_id == course_id,
                CourseModule.status == ContentStatus.PUBLISHED,
                Lesson.status == ContentStatus.PUBLISHED,
            )
        ).all()
    ]
    if not lesson_ids:
        return 0, 0, 0

    step_rows = db.execute(select(LessonStep.id, LessonStep.block_type).where(LessonStep.lesson_id.in_(lesson_ids))).all()
    quiz_ids = [quiz_id for (quiz_id,) in db.execute(select(LessonQuiz.id).where(LessonQuiz.lesson_id.in_(lesson_ids))).all()]
    total_units = len(step_rows) + len(quiz_ids)
    if total_units == 0:
        return 0, 0, 0

    step_ids = [step_id for step_id, _ in step_rows]
    rewards_map = {
        item.task_id: int(item.xp_awarded or 0)
        for item in db.scalars(
            select(StudentTaskReward).where(
                StudentTaskReward.user_id == user_id,
                StudentTaskReward.task_id.in_(step_ids) if step_ids else False,
            )
        ).all()
    }

    latest_submissions: dict[int, ScratchSubmission] = {}
    if step_ids:
        submissions = db.scalars(
            select(ScratchSubmission)
            .where(
                ScratchSubmission.user_id == user_id,
                ScratchSubmission.task_id.in_(step_ids),
            )
            .order_by(ScratchSubmission.task_id.asc(), ScratchSubmission.created_at.desc(), ScratchSubmission.id.desc())
        ).all()
        latest_any: dict[int, ScratchSubmission] = {}
        latest_visible: dict[int, ScratchSubmission] = {}
        for submission in submissions:
            if submission.task_id not in latest_any:
                latest_any[submission.task_id] = submission
            if submission.status != ScratchSubmissionStatus.DRAFT and submission.task_id not in latest_visible:
                latest_visible[submission.task_id] = submission
        for task_id in step_ids:
            picked = latest_visible.get(task_id) or latest_any.get(task_id)
            if picked is not None:
                latest_submissions[task_id] = picked

    quiz_progress_map = {
        item.quiz_id: item
        for item in db.scalars(
            select(TaskProgress).where(
                TaskProgress.student_id == user_id,
                TaskProgress.quiz_id.in_(quiz_ids) if quiz_ids else False,
            )
        ).all()
    }

    completed_units = 0
    for step_id, block_type in step_rows:
        if block_type == StepBlockType.SCRATCH:
            submission = latest_submissions.get(step_id)
            if submission and child_status_label(submission) == "выполнено":
                completed_units += 1
        elif rewards_map.get(step_id, 0) >= CONTENT_STEP_XP:
            completed_units += 1

    for quiz_id in quiz_ids:
        progress = quiz_progress_map.get(quiz_id)
        if progress and progress.status == TaskProgressStatus.COMPLETED:
            completed_units += 1

    percent = round((completed_units / total_units) * 100)
    return completed_units, total_units, percent
