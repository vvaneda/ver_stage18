from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.course import (
    ContentStatus,
    Course,
    CourseModule,
    Lesson,
    LessonProgress,
    LessonProgressStatus,
    LessonQuiz,
    LessonStep,
    StepBlockType,
    TaskProgress,
    TaskProgressStatus,
)
from app.models.group import Group
from app.models.scratch_submission import ScratchSubmission, ScratchSubmissionStatus
from app.models.student_quiz_reward import StudentQuizReward
from app.models.student_task_reward import StudentTaskReward
from app.models.user import User, UserRole
from app.schemas.gamification import StudentAchievement, StudentGamificationResponse, StudentTaskProgressItem
from app.services.gamification import CONTENT_STEP_XP, QUIZ_STEP_XP, child_status_label, level_state_from_level_progress
from app.services.xp_wallet import wallet_for_user
from app.services.progress import is_lesson_unlocked_for_student

router = APIRouter(prefix="/cabinet", tags=["cabinet"])


def _locked_achievements() -> list[StudentAchievement]:
    preset = [
        ("growth_tasks_1", "growth_tasks", 1, "Я прокачиваюсь: практика I", "🧩", "Заверши 5 учебных заданий.", 0, 5, "заданий"),
        ("growth_tasks_2", "growth_tasks", 2, "Я прокачиваюсь: практика II", "🧩", "Заверши 15 учебных заданий.", 0, 15, "заданий"),
        ("growth_tasks_3", "growth_tasks", 3, "Я прокачиваюсь: практика III", "🧩", "Заверши 30 учебных заданий.", 0, 30, "заданий"),
        ("growth_quiz_1", "growth_quiz", 1, "Я прокачиваюсь: квизы I", "🧠", "Реши 5 квизов правильно.", 0, 5, "квизов"),
        ("growth_quiz_2", "growth_quiz", 2, "Я прокачиваюсь: квизы II", "🧠", "Реши 15 квизов правильно.", 0, 15, "квизов"),
        ("growth_quiz_3", "growth_quiz", 3, "Я прокачиваюсь: квизы III", "🧠", "Реши 30 квизов правильно.", 0, 30, "квизов"),
        ("growth_scratch_1", "growth_scratch", 1, "Я прокачиваюсь: Scratch I", "🎮", "Успешно выполни 3 Scratch-задания.", 0, 3, "scratch"),
        ("growth_scratch_2", "growth_scratch", 2, "Я прокачиваюсь: Scratch II", "🎮", "Успешно выполни 8 Scratch-заданий.", 0, 8, "scratch"),
        ("growth_scratch_3", "growth_scratch", 3, "Я прокачиваюсь: Scratch III", "🎮", "Успешно выполни 15 Scratch-заданий.", 0, 15, "scratch"),
        ("growth_attempts_1", "growth_attempts", 1, "Я прокачиваюсь: настойчивость I", "🛠", "Сделай 10 попыток в заданиях.", 0, 10, "попыток"),
        ("growth_attempts_2", "growth_attempts", 2, "Я прокачиваюсь: настойчивость II", "🛠", "Сделай 25 попыток в заданиях.", 0, 25, "попыток"),
        ("growth_attempts_3", "growth_attempts", 3, "Я прокачиваюсь: настойчивость III", "🛠", "Сделай 50 попыток в заданиях.", 0, 50, "попыток"),
        ("growth_xp_1", "growth_xp", 1, "Я прокачиваюсь: XP I", "✨", "Набери 150 XP.", 0, 150, "xp"),
        ("growth_xp_2", "growth_xp", 2, "Я прокачиваюсь: XP II", "✨", "Набери 400 XP.", 0, 400, "xp"),
        ("growth_xp_3", "growth_xp", 3, "Я прокачиваюсь: XP III", "✨", "Набери 800 XP.", 0, 800, "xp"),
        ("growth_streak_1", "growth_streak", 1, "Я прокачиваюсь: серия I", "🔥", "Собери лучшую серию 3 дня.", 0, 3, "дней"),
        ("growth_streak_2", "growth_streak", 2, "Я прокачиваюсь: серия II", "🔥", "Собери лучшую серию 7 дней.", 0, 7, "дней"),
        ("growth_streak_3", "growth_streak", 3, "Я прокачиваюсь: серия III", "🔥", "Собери лучшую серию 14 дней.", 0, 14, "дней"),
    ]
    return [
        StudentAchievement(
            key=key,
            group_key=group_key,
            level=level,
            title=title,
            icon=icon,
            description=description,
            current_value=current,
            target_value=target,
            metric_unit=unit,
            unlocked=False,
        )
        for key, group_key, level, title, icon, description, current, target, unit in preset
    ]


@router.get("/student")
def student_cabinet(user: User = Depends(require_roles(UserRole.STUDENT))) -> dict[str, str]:
    return {"role": user.role.value, "message": "Student cabinet"}


@router.get("/student/progress", response_model=StudentGamificationResponse)
def student_progress(
    user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentGamificationResponse:
    group = db.scalar(select(Group).where(Group.id == user.group_id)) if user.group_id else None
    assigned_course_id = group.assigned_course_id if group else None

    wallet = wallet_for_user(db, user)
    level_state = level_state_from_level_progress(user.level, user.current_xp)
    if assigned_course_id is None:
        return StudentGamificationResponse(
            total_tasks=0,
            completed_tasks=0,
            progress_percent=0,
            level=level_state.level,
            total_xp=wallet.earned_xp,
            spent_xp=wallet.spent_xp,
            available_xp=wallet.available_xp,
            effective_xp=wallet.effective_xp,
            current_level_xp=level_state.current_level_xp,
            next_level_xp=level_state.next_level_xp,
            tasks=[],
            achievements=_locked_achievements(),
            motivational_message="Присоединяйся к курсу, и начнем приключение в программировании!",
        )

    course = db.scalar(
        select(Course).where(
            Course.id == assigned_course_id,
            Course.status == ContentStatus.PUBLISHED,
        )
    )
    if course is None:
        return StudentGamificationResponse(
            total_tasks=0,
            completed_tasks=0,
            progress_percent=0,
            level=level_state.level,
            total_xp=wallet.earned_xp,
            spent_xp=wallet.spent_xp,
            available_xp=wallet.available_xp,
            effective_xp=wallet.effective_xp,
            current_level_xp=level_state.current_level_xp,
            next_level_xp=level_state.next_level_xp,
            tasks=[],
            achievements=_locked_achievements(),
            motivational_message="Курс пока готовится. Скоро появятся задания!",
        )

    lesson_rows = db.execute(
        select(Lesson, CourseModule)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .where(
            CourseModule.course_id == course.id,
            CourseModule.status == ContentStatus.PUBLISHED,
            Lesson.status == ContentStatus.PUBLISHED,
        )
        .order_by(CourseModule.order.asc(), Lesson.order.asc(), Lesson.id.asc())
    ).all()
    ordered_lessons = [lesson for lesson, _ in lesson_rows]
    lesson_ids = [lesson.id for lesson in ordered_lessons]

    if not lesson_ids:
        return StudentGamificationResponse(
            total_tasks=0,
            completed_tasks=0,
            progress_percent=0,
            level=level_state.level,
            total_xp=wallet.earned_xp,
            spent_xp=wallet.spent_xp,
            available_xp=wallet.available_xp,
            effective_xp=wallet.effective_xp,
            current_level_xp=level_state.current_level_xp,
            next_level_xp=level_state.next_level_xp,
            tasks=[],
            achievements=_locked_achievements(),
            motivational_message="Курс пока готовится. Скоро появятся задания!",
        )

    step_rows = db.execute(
        select(LessonStep, Lesson, CourseModule)
        .join(Lesson, Lesson.id == LessonStep.lesson_id)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .where(LessonStep.lesson_id.in_(lesson_ids))
        .order_by(CourseModule.order.asc(), Lesson.order.asc(), LessonStep.order.asc(), LessonStep.id.asc())
    ).all()

    quiz_rows = db.execute(
        select(LessonQuiz, Lesson, CourseModule)
        .join(Lesson, Lesson.id == LessonQuiz.lesson_id)
        .join(CourseModule, CourseModule.id == Lesson.module_id)
        .where(LessonQuiz.lesson_id.in_(lesson_ids))
        .order_by(CourseModule.order.asc(), Lesson.order.asc(), LessonQuiz.order.asc(), LessonQuiz.id.asc())
    ).all()

    steps_by_lesson: dict[int, list[LessonStep]] = {}
    for step, lesson, _ in step_rows:
        steps_by_lesson.setdefault(step.lesson_id, []).append(step)

    quizzes_by_lesson: dict[int, list[LessonQuiz]] = {}
    for quiz, lesson, _ in quiz_rows:
        quizzes_by_lesson.setdefault(quiz.lesson_id, []).append(quiz)

    step_ids = [step.id for step, _, _ in step_rows]
    quiz_ids = [quiz.id for quiz, _, _ in quiz_rows]

    step_rewards = {
        item.task_id: item
        for item in db.scalars(
            select(StudentTaskReward).where(
                StudentTaskReward.user_id == user.id,
                StudentTaskReward.task_id.in_(step_ids) if step_ids else False,
            )
        ).all()
    }
    quiz_rewards = {
        item.quiz_id: item
        for item in db.scalars(
            select(StudentQuizReward).where(
                StudentQuizReward.user_id == user.id,
                StudentQuizReward.quiz_id.in_(quiz_ids) if quiz_ids else False,
            )
        ).all()
    }

    progress_map = {
        item.lesson_id: item
        for item in db.scalars(
            select(LessonProgress).where(
                LessonProgress.student_id == user.id,
                LessonProgress.lesson_id.in_(lesson_ids),
            )
        ).all()
    }

    task_progress_map = {
        item.quiz_id: item
        for item in db.scalars(
            select(TaskProgress).where(
                TaskProgress.student_id == user.id,
                TaskProgress.lesson_id.in_(lesson_ids),
            )
        ).all()
    }

    latest_submissions: dict[int, ScratchSubmission] = {}
    submissions_by_task: dict[int, list[ScratchSubmission]] = {}
    total_attempts = 0
    if step_ids:
        submissions = db.scalars(
            select(ScratchSubmission)
            .where(
                ScratchSubmission.user_id == user.id,
                ScratchSubmission.task_id.in_(step_ids),
            )
            .order_by(ScratchSubmission.task_id.asc(), ScratchSubmission.created_at.desc(), ScratchSubmission.id.desc())
        ).all()
        latest_any: dict[int, ScratchSubmission] = {}
        latest_visible: dict[int, ScratchSubmission] = {}
        for submission in submissions:
            submissions_by_task.setdefault(submission.task_id, []).append(submission)
            if submission.task_id not in latest_any:
                latest_any[submission.task_id] = submission
            if submission.status != ScratchSubmissionStatus.DRAFT and submission.task_id not in latest_visible:
                latest_visible[submission.task_id] = submission
        for task_id in step_ids:
            picked = latest_visible.get(task_id) or latest_any.get(task_id)
            if picked is not None:
                latest_submissions[task_id] = picked
        total_attempts += len(submissions)

    total_attempts += sum(item.attempts_count for item in task_progress_map.values())

    current_lesson_id: int | None = None
    for lesson in ordered_lessons:
        if not is_lesson_unlocked_for_student(db, lesson.id, user.id, course.id):
            continue
        lesson_progress = progress_map.get(lesson.id)
        if lesson_progress is None or lesson_progress.status != LessonProgressStatus.COMPLETED:
            current_lesson_id = lesson.id
            break
    if current_lesson_id is None:
        for lesson in reversed(ordered_lessons):
            if is_lesson_unlocked_for_student(db, lesson.id, user.id, course.id):
                current_lesson_id = lesson.id
                break

    items: list[StudentTaskProgressItem] = []
    completed_tasks = 0
    total_course_units = 0

    passed_quizzes_count = 0
    scratch_completed_count = 0

    def should_show(status_value: str, lesson_id: int) -> bool:
        if status_value in {"выполнено", "проверяется", "попробуй еще"}:
            return True
        return current_lesson_id is not None and lesson_id == current_lesson_id

    for lesson in ordered_lessons:
        lesson_steps = steps_by_lesson.get(lesson.id, [])
        lesson_quizzes = quizzes_by_lesson.get(lesson.id, [])

        for step in lesson_steps:
            total_course_units += 1
            if step.block_type == StepBlockType.SCRATCH:
                latest = latest_submissions.get(step.id)
                status_label = child_status_label(latest)
                reward = step_rewards.get(step.id)
                xp_earned = int(reward.xp_awarded if reward else 0)
                max_xp = 100

                if status_label == "выполнено":
                    completed_tasks += 1
                    scratch_completed_count += 1

                if should_show(status_label, lesson.id):
                    items.append(
                        StudentTaskProgressItem(
                            unit_id=f"step-{step.id}",
                            task_id=step.id,
                            lesson_id=lesson.id,
                            lesson_title=lesson.title,
                            task_title=step.title or f"Задание #{step.id}",
                            task_type=step.scratch_task_type.value if step.scratch_task_type else "scratch_creative",
                            status=status_label,
                            xp_earned=xp_earned,
                            max_xp=max_xp,
                        )
                    )
            else:
                reward = step_rewards.get(step.id)
                is_completed = bool(reward and int(reward.xp_awarded or 0) >= CONTENT_STEP_XP)
                if is_completed:
                    completed_tasks += 1
                status_label = "выполнено" if is_completed else "в процессе"
                if should_show(status_label, lesson.id):
                    items.append(
                        StudentTaskProgressItem(
                            unit_id=f"step-{step.id}",
                            task_id=step.id,
                            lesson_id=lesson.id,
                            lesson_title=lesson.title,
                            task_title=step.title or f"Шаг #{step.id}",
                            task_type=step.block_type.value,
                            status=status_label,
                            xp_earned=int(reward.xp_awarded if reward else 0),
                            max_xp=CONTENT_STEP_XP,
                        )
                    )

        for quiz in lesson_quizzes:
            total_course_units += 1
            quiz_progress = task_progress_map.get(quiz.id)
            is_completed = bool(quiz_progress and quiz_progress.status == TaskProgressStatus.COMPLETED)
            reward = quiz_rewards.get(quiz.id)
            if is_completed:
                completed_tasks += 1
                passed_quizzes_count += 1
            status_label = "выполнено" if is_completed else "в процессе"
            if should_show(status_label, lesson.id):
                items.append(
                    StudentTaskProgressItem(
                        unit_id=f"quiz-{quiz.id}",
                        task_id=quiz.id,
                        lesson_id=lesson.id,
                        lesson_title=lesson.title,
                        task_title=quiz.question,
                        task_type="quiz",
                        status=status_label,
                        xp_earned=int(reward.xp_awarded if reward else 0),
                        max_xp=QUIZ_STEP_XP,
                    )
                )

    progress_percent = 0 if total_course_units == 0 else round((completed_tasks / total_course_units) * 100)

    achievements: list[StudentAchievement] = []

    def add_achievement(
        key: str,
        group_key: str,
        level: int,
        title: str,
        icon: str,
        description: str,
        current_value: int,
        target_value: int,
        metric_unit: str,
        unlocked: bool,
    ) -> None:
        achievements.append(
            StudentAchievement(
                key=key,
                group_key=group_key,
                level=level,
                title=title,
                icon=icon,
                description=description,
                current_value=current_value,
                target_value=target_value,
                metric_unit=metric_unit,
                unlocked=unlocked,
            )
        )

    longest_streak_value = int(user.longest_streak or 0)

    add_achievement("growth_tasks_1", "growth_tasks", 1, "Я прокачиваюсь: практика I", "🧩", "Заверши 5 учебных заданий.", completed_tasks, 5, "заданий", completed_tasks >= 5)
    add_achievement("growth_tasks_2", "growth_tasks", 2, "Я прокачиваюсь: практика II", "🧩", "Заверши 15 учебных заданий.", completed_tasks, 15, "заданий", completed_tasks >= 15)
    add_achievement("growth_tasks_3", "growth_tasks", 3, "Я прокачиваюсь: практика III", "🧩", "Заверши 30 учебных заданий.", completed_tasks, 30, "заданий", completed_tasks >= 30)

    add_achievement("growth_quiz_1", "growth_quiz", 1, "Я прокачиваюсь: квизы I", "🧠", "Реши 5 квизов правильно.", passed_quizzes_count, 5, "квизов", passed_quizzes_count >= 5)
    add_achievement("growth_quiz_2", "growth_quiz", 2, "Я прокачиваюсь: квизы II", "🧠", "Реши 15 квизов правильно.", passed_quizzes_count, 15, "квизов", passed_quizzes_count >= 15)
    add_achievement("growth_quiz_3", "growth_quiz", 3, "Я прокачиваюсь: квизы III", "🧠", "Реши 30 квизов правильно.", passed_quizzes_count, 30, "квизов", passed_quizzes_count >= 30)

    add_achievement("growth_scratch_1", "growth_scratch", 1, "Я прокачиваюсь: Scratch I", "🎮", "Успешно выполни 3 Scratch-задания.", scratch_completed_count, 3, "scratch", scratch_completed_count >= 3)
    add_achievement("growth_scratch_2", "growth_scratch", 2, "Я прокачиваюсь: Scratch II", "🎮", "Успешно выполни 8 Scratch-заданий.", scratch_completed_count, 8, "scratch", scratch_completed_count >= 8)
    add_achievement("growth_scratch_3", "growth_scratch", 3, "Я прокачиваюсь: Scratch III", "🎮", "Успешно выполни 15 Scratch-заданий.", scratch_completed_count, 15, "scratch", scratch_completed_count >= 15)

    add_achievement("growth_attempts_1", "growth_attempts", 1, "Я прокачиваюсь: настойчивость I", "🛠", "Сделай 10 попыток в заданиях.", total_attempts, 10, "попыток", total_attempts >= 10)
    add_achievement("growth_attempts_2", "growth_attempts", 2, "Я прокачиваюсь: настойчивость II", "🛠", "Сделай 25 попыток в заданиях.", total_attempts, 25, "попыток", total_attempts >= 25)
    add_achievement("growth_attempts_3", "growth_attempts", 3, "Я прокачиваюсь: настойчивость III", "🛠", "Сделай 50 попыток в заданиях.", total_attempts, 50, "попыток", total_attempts >= 50)

    earned_xp = wallet.earned_xp
    add_achievement("growth_xp_1", "growth_xp", 1, "Я прокачиваюсь: XP I", "✨", "Набери 150 XP.", earned_xp, 150, "xp", earned_xp >= 150)
    add_achievement("growth_xp_2", "growth_xp", 2, "Я прокачиваюсь: XP II", "✨", "Набери 400 XP.", earned_xp, 400, "xp", earned_xp >= 400)
    add_achievement("growth_xp_3", "growth_xp", 3, "Я прокачиваюсь: XP III", "✨", "Набери 800 XP.", earned_xp, 800, "xp", earned_xp >= 800)

    add_achievement("growth_streak_1", "growth_streak", 1, "Я прокачиваюсь: серия I", "🔥", "Собери лучшую серию 3 дня.", longest_streak_value, 3, "дней", longest_streak_value >= 3)
    add_achievement("growth_streak_2", "growth_streak", 2, "Я прокачиваюсь: серия II", "🔥", "Собери лучшую серию 7 дней.", longest_streak_value, 7, "дней", longest_streak_value >= 7)
    add_achievement("growth_streak_3", "growth_streak", 3, "Я прокачиваюсь: серия III", "🔥", "Собери лучшую серию 14 дней.", longest_streak_value, 14, "дней", longest_streak_value >= 14)

    if completed_tasks == 0:
        motivation = "Сделай первый шаг. У тебя точно получится!"
    elif completed_tasks == total_course_units and total_course_units > 0:
        motivation = "Ты справился! Все задания пройдены."
    else:
        motivation = "Отлично! Продолжай, ты уже очень близко к следующему уровню."

    return StudentGamificationResponse(
        total_tasks=total_course_units,
        completed_tasks=completed_tasks,
        progress_percent=progress_percent,
        level=level_state.level,
        total_xp=wallet.earned_xp,
        spent_xp=wallet.spent_xp,
        available_xp=wallet.available_xp,
        effective_xp=wallet.effective_xp,
        current_level_xp=level_state.current_level_xp,
        next_level_xp=level_state.next_level_xp,
        tasks=items,
        achievements=achievements,
        motivational_message=motivation,
    )


@router.get("/teacher")
def teacher_cabinet(user: User = Depends(require_roles(UserRole.TEACHER))) -> dict[str, str]:
    return {"role": user.role.value, "message": "Teacher cabinet"}


@router.get("/admin")
def admin_cabinet(user: User = Depends(require_roles(UserRole.ADMIN))) -> dict[str, str]:
    return {"role": user.role.value, "message": "Admin cabinet"}
