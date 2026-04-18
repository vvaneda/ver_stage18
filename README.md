# Scratch Learning Platform (Stage 8)

Этап 8: модуль прогресса по урокам, заданиям и курсам.

## Стек
- Frontend: React + TypeScript + Tailwind CSS
- Backend: FastAPI
- DB: PostgreSQL
- ORM: SQLAlchemy
- Миграции: Alembic
- Тесты: pytest, Vitest + React Testing Library
- Контейнеризация: Docker + docker-compose

## Реализовано в этапе 8
- Сущность `lesson_steps` (шаги урока):
  - `title`
  - `block_type` (`text` / `image` / `video`)
  - `content`
  - `media_url`
  - `order`
- Сущность `lesson_progress` (состояние прохождения урока учеником):
  - `in_progress`
  - `completed`
  - `current_step_index`
- Сущности прогресса:
  - `lesson_progress` (статус, выполненные шаги/задания, процент)
  - `task_progress` (прогресс задания-квиза, попытки, процент)
  - `course_progress` (прогресс по курсу, процент, завершённые уроки)
- Backend API для учителя:
  - сводный прогресс группы: `/groups/teacher/{group_id}/progress`
- Backend API для ученика:
  - прогресс урока пересчитывается автоматически при шагах/квизах
  - прогресс курса пересчитывается автоматически при обновлении прогресса уроков
  - логика блокировки следующего урока до завершения предыдущего
- Frontend:
  - ученик видит проценты прогресса урока и курса
  - ученик видит заблокированные/доступные уроки по логике прогресса
  - учитель видит сводный прогресс учеников по группе и курсам

## Подготовка
```bash
cd /Users/komilakasimova/scratchmg
cp .env.example .env
```

## Запуск через Docker
```bash
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`
- Health: `http://localhost:8000/health`

## Локальный запуск без Docker
### Backend
```bash
cd /Users/komilakasimova/scratchmg
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend
```bash
cd /Users/komilakasimova/scratchmg/frontend
npm install
npm run dev
```

## Тесты
### Backend
```bash
cd /Users/komilakasimova/scratchmg
source .venv/bin/activate
cd backend
python -m pytest
```

### Frontend
```bash
cd /Users/komilakasimova/scratchmg/frontend
npm test
```

## Ручная проверка этапа 8
1. Зарегистрировать учителя и ученика.
2. Под учителем создать курс/модуль/урок в статусе `published`.
3. В структуре курса открыть урок (`/lessons/:lessonId`) под учителем.
4. Добавить несколько шагов урока (разные `order`, типы `text/image/video`).
5. Под учеником открыть этот же урок.
6. Нажать `Начать урок` и пройти шаги кнопкой `Следующий шаг`.
7. Обновить страницу во время прохождения: текущий шаг должен сохраниться.
8. Под учеником открыть структуру курса и проверить, что следующий урок закрыт до завершения предыдущего.
9. Пройти первый урок (теория + квиз), обновить страницу и проверить сохранение процентов.
10. Проверить, что второй урок стал доступен, а прогресс курса пересчитался.
11. Под учителем открыть группу и проверить сводный прогресс учеников.
