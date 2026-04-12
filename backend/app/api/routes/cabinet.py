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
    ScratchTaskType,
    StepBlockType,
    TaskProgress,
    TaskProgressStatus,
)
from app.models.group import Group
from app.models.scratch_submission import ScratchSubmission, ScratchSubmissionResult, ScratchSubmissionStatus
from app.models.student_quiz_reward import StudentQuizReward
from app.models.student_task_reward import StudentTaskReward
from app.models.user import User, UserRole
from app.schemas.gamification import StudentAchievement, StudentGamificationResponse, StudentTaskProgressItem
from app.services.gamification import CONTENT_STEP_XP, QUIZ_STEP_XP, child_status_label, level_state_from_xp
from app.services.progress import is_lesson_unlocked_for_student

router = APIRouter(prefix="/cabinet", tags=["cabinet"])


def _locked_achievements() -> list[StudentAchievement]:
    preset = [
        ("first_task", "first_task", 1, "Первое задание выполнено", "⭐", "Заверши любое задание в курсе.", 0, 1, "действий"),
        ("task_steps_1", "task_steps", 1, "Шаг за шагом I", "🧩", "Заверши 3 задания.", 0, 3, "заданий"),
        ("task_steps_2", "task_steps", 2, "Шаг за шагом II", "🧩", "Заверши 6 заданий.", 0, 6, "заданий"),
        ("task_steps_3", "task_steps", 3, "Шаг за шагом III", "🧩", "Заверши 10 заданий.", 0, 10, "заданий"),
        ("script_master_1", "script_master", 1, "Мастер скриптов I", "📜", "Заверши 2 Scratch-задания.", 0, 2, "scratch"),
        ("script_master_2", "script_master", 2, "Мастер скриптов II", "📜", "Заверши 5 Scratch-заданий.", 0, 5, "scratch"),
        ("script_master_3", "script_master", 3, "Мастер скриптов III", "📜", "Заверши 9 Scratch-заданий.", 0, 9, "scratch"),
        ("explorer_1", "explorer", 1, "Исследователь I", "🧭", "Сделай 5 попыток в заданиях.", 0, 5, "попыток"),
        ("explorer_2", "explorer", 2, "Исследователь II", "🧭", "Сделай 15 попыток в заданиях.", 0, 15, "попыток"),
        ("explorer_3", "explorer", 3, "Исследователь III", "🧭", "Сделай 30 попыток в заданиях.", 0, 30, "попыток"),
        ("loop_master_1", "loop_master", 1, "Мастер циклов I", "🔁", "Пройди 1 структурное задание с циклом.", 0, 1, "циклов"),
        ("loop_master_2", "loop_master", 2, "Мастер циклов II", "🔁", "Пройди 3 структурных задания с циклом.", 0, 3, "циклов"),
        ("loop_master_3", "loop_master", 3, "Мастер циклов III", "🔁", "Пройди 5 структурных заданий с циклом.", 0, 5, "циклов"),
        ("creator_1", "creator", 1, "Творец I", "🎨", "Получи проверку 1 творческой работы.", 0, 1, "работ"),
        ("creator_2", "creator", 2, "Творец II", "🎨", "Получи проверку 3 творческих работ.", 0, 3, "работ"),
        ("creator_3", "creator", 3, "Творец III", "🎨", "Получи проверку 5 творческих работ.", 0, 5, "работ"),
        ("idea_star_1", "idea_star", 1, "Звезда идей I", "💡", "Получи статус 'выполнено' в 1 творческой работе.", 0, 1, "работ"),
        ("idea_star_2", "idea_star", 2, "Звезда идей II", "💡", "Получи статус 'выполнено' в 3 творческих работах.", 0, 3, "работ"),
        ("idea_star_3", "idea_star", 3, "Звезда идей III", "💡", "Получи статус 'выполнено' в 5 творческих работах.", 0, 5, "работ"),
        ("perfect_1", "perfect", 1, "Точная работа I", "🎯", "Получи 100 баллов за проверку 1 раз.", 0, 1, "раз"),
        ("perfect_2", "perfect", 2, "Точная работа II", "🎯", "Получи 100 баллов за проверку 3 раза.", 0, 3, "раз"),
        ("first_try_1", "first_try", 1, "С первого раза I", "⚡", "Пройди задание с первой попытки.", 0, 1, "раз"),
        ("comeback_1", "comeback", 1, "Я не сдаюсь I", "🧠", "Пройди задание после нескольких попыток.", 0, 1, "раз"),
        ("comeback_2", "comeback", 2, "Я не сдаюсь II", "🧠", "Пройди 3 задания после нескольких попыток.", 0, 3, "раз"),
        ("xp_collector_1", "xp_collector", 1, "Собиратель XP I", "✨", "Набери 100 XP.", 0, 100, "xp"),
        ("xp_collector_2", "xp_collector", 2, "Собиратель XP II", "✨", "Набери 300 XP.", 0, 300, "xp"),
        ("xp_collector_3", "xp_collector", 3, "Собиратель XP III", "✨", "Набери 600 XP.", 0, 600, "xp"),
        ("level_1", "level", 1, "Юный программист I", "🚀", "Достигни 2 уровня.", 0, 2, "уровня"),
        ("level_2", "level", 2, "Юный программист II", "🚀", "Достигни 5 уровня.", 0, 5, "уровня"),
        ("level_3", "level", 3, "Юный программист III", "🚀", "Достигни 8 уровня.", 0, 8, "уровня"),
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

    level_state = level_state_from_xp(user.xp_total)
    if assigned_course_id is None:
        return StudentGamificationResponse(
            total_tasks=0,
            completed_tasks=0,
            progress_percent=0,
            level=level_state.level,
            total_xp=level_state.total_xp,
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
            total_xp=level_state.total_xp,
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
            total_xp=level_state.total_xp,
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

    loop_master_count = 0
    creative_checked_count = 0
    creative_pass_count = 0
    perfect_score_count = 0
    first_try_pass_count = 0
    retried_success_count = 0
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
                if latest is not None and latest.status == ScratchSubmissionStatus.CHECKED and latest.score == 100:
                    perfect_score_count += 1
                if step.scratch_task_type != ScratchTaskType.STRUCTURAL and latest is not None and latest.status == ScratchSubmissionStatus.CHECKED:
                    creative_checked_count += 1
                    if latest.result == ScratchSubmissionResult.PASS:
                        creative_pass_count += 1
                if (
                    step.scratch_task_type == ScratchTaskType.STRUCTURAL
                    and isinstance(step.scratch_rules, dict)
                    and bool(step.scratch_rules.get("require_loop"))
                    and latest is not None
                    and latest.result == ScratchSubmissionResult.PASS
                ):
                    loop_master_count += 1
                task_attempts = submissions_by_task.get(step.id, [])
                non_draft_attempts = [item for item in task_attempts if item.status != ScratchSubmissionStatus.DRAFT]
                if non_draft_attempts:
                    oldest_non_draft = non_draft_attempts[-1]
                    if oldest_non_draft.result == ScratchSubmissionResult.PASS:
                        first_try_pass_count += 1
                    latest_non_draft = non_draft_attempts[0]
                    if len(non_draft_attempts) >= 2 and latest_non_draft.result == ScratchSubmissionResult.PASS:
                        retried_success_count += 1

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

    add_achievement("first_task", "first_task", 1, "Первое задание выполнено", "⭐", "Заверши любое задание в курсе.", completed_tasks, 1, "действий", completed_tasks >= 1)
    add_achievement("task_steps_1", "task_steps", 1, "Шаг за шагом I", "🧩", "Заверши 3 задания.", completed_tasks, 3, "заданий", completed_tasks >= 3)
    add_achievement("task_steps_2", "task_steps", 2, "Шаг за шагом II", "🧩", "Заверши 6 заданий.", completed_tasks, 6, "заданий", completed_tasks >= 6)
    add_achievement("task_steps_3", "task_steps", 3, "Шаг за шагом III", "🧩", "Заверши 10 заданий.", completed_tasks, 10, "заданий", completed_tasks >= 10)
    add_achievement("script_master_1", "script_master", 1, "Мастер скриптов I", "📜", "Заверши 2 Scratch-задания.", scratch_completed_count, 2, "scratch", scratch_completed_count >= 2)
    add_achievement("script_master_2", "script_master", 2, "Мастер скриптов II", "📜", "Заверши 5 Scratch-заданий.", scratch_completed_count, 5, "scratch", scratch_completed_count >= 5)
    add_achievement("script_master_3", "script_master", 3, "Мастер скриптов III", "📜", "Заверши 9 Scratch-заданий.", scratch_completed_count, 9, "scratch", scratch_completed_count >= 9)
    add_achievement("explorer_1", "explorer", 1, "Исследователь I", "🧭", "Сделай 5 попыток в заданиях.", total_attempts, 5, "попыток", total_attempts >= 5)
    add_achievement("explorer_2", "explorer", 2, "Исследователь II", "🧭", "Сделай 15 попыток в заданиях.", total_attempts, 15, "попыток", total_attempts >= 15)
    add_achievement("explorer_3", "explorer", 3, "Исследователь III", "🧭", "Сделай 30 попыток в заданиях.", total_attempts, 30, "попыток", total_attempts >= 30)
    add_achievement("loop_master_1", "loop_master", 1, "Мастер циклов I", "🔁", "Пройди 1 структурное задание с циклом.", loop_master_count, 1, "циклов", loop_master_count >= 1)
    add_achievement("loop_master_2", "loop_master", 2, "Мастер циклов II", "🔁", "Пройди 3 структурных задания с циклом.", loop_master_count, 3, "циклов", loop_master_count >= 3)
    add_achievement("loop_master_3", "loop_master", 3, "Мастер циклов III", "🔁", "Пройди 5 структурных заданий с циклом.", loop_master_count, 5, "циклов", loop_master_count >= 5)
    add_achievement("creator_1", "creator", 1, "Творец I", "🎨", "Получи проверку 1 творческой работы.", creative_checked_count, 1, "работ", creative_checked_count >= 1)
    add_achievement("creator_2", "creator", 2, "Творец II", "🎨", "Получи проверку 3 творческих работ.", creative_checked_count, 3, "работ", creative_checked_count >= 3)
    add_achievement("creator_3", "creator", 3, "Творец III", "🎨", "Получи проверку 5 творческих работ.", creative_checked_count, 5, "работ", creative_checked_count >= 5)
    add_achievement("idea_star_1", "idea_star", 1, "Звезда идей I", "💡", "Получи статус 'выполнено' в 1 творческой работе.", creative_pass_count, 1, "работ", creative_pass_count >= 1)
    add_achievement("idea_star_2", "idea_star", 2, "Звезда идей II", "💡", "Получи статус 'выполнено' в 3 творческих работах.", creative_pass_count, 3, "работ", creative_pass_count >= 3)
    add_achievement("idea_star_3", "idea_star", 3, "Звезда идей III", "💡", "Получи статус 'выполнено' в 5 творческих работах.", creative_pass_count, 5, "работ", creative_pass_count >= 5)
    add_achievement("perfect_1", "perfect", 1, "Точная работа I", "🎯", "Получи 100 баллов за проверку 1 раз.", perfect_score_count, 1, "раз", perfect_score_count >= 1)
    add_achievement("perfect_2", "perfect", 2, "Точная работа II", "🎯", "Получи 100 баллов за проверку 3 раза.", perfect_score_count, 3, "раз", perfect_score_count >= 3)
    add_achievement("first_try_1", "first_try", 1, "С первого раза I", "⚡", "Пройди задание с первой попытки.", first_try_pass_count, 1, "раз", first_try_pass_count >= 1)
    add_achievement("comeback_1", "comeback", 1, "Я не сдаюсь I", "🧠", "Пройди задание после нескольких попыток.", retried_success_count, 1, "раз", retried_success_count >= 1)
    add_achievement("comeback_2", "comeback", 2, "Я не сдаюсь II", "🧠", "Пройди 3 задания после нескольких попыток.", retried_success_count, 3, "раз", retried_success_count >= 3)
    add_achievement("xp_collector_1", "xp_collector", 1, "Собиратель XP I", "✨", "Набери 100 XP.", level_state.total_xp, 100, "xp", level_state.total_xp >= 100)
    add_achievement("xp_collector_2", "xp_collector", 2, "Собиратель XP II", "✨", "Набери 300 XP.", level_state.total_xp, 300, "xp", level_state.total_xp >= 300)
    add_achievement("xp_collector_3", "xp_collector", 3, "Собиратель XP III", "✨", "Набери 600 XP.", level_state.total_xp, 600, "xp", level_state.total_xp >= 600)
    add_achievement("level_1", "level", 1, "Юный программист I", "🚀", "Достигни 2 уровня.", level_state.level, 2, "уровня", level_state.level >= 2)
    add_achievement("level_2", "level", 2, "Юный программист II", "🚀", "Достигни 5 уровня.", level_state.level, 5, "уровня", level_state.level >= 5)
    add_achievement("level_3", "level", 3, "Юный программист III", "🚀", "Достигни 8 уровня.", level_state.level, 8, "уровня", level_state.level >= 8)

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
        total_xp=level_state.total_xp,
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
