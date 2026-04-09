# Scratch Learning Platform (Stage 6)

Этап 6: теоретические шаги урока и прохождение урока.

## Стек
- Frontend: React + TypeScript + Tailwind CSS
- Backend: FastAPI
- DB: PostgreSQL
- ORM: SQLAlchemy
- Миграции: Alembic
- Тесты: pytest, Vitest + React Testing Library
- Контейнеризация: Docker + docker-compose

## Реализовано в этапе 6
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
- Backend API для учителя:
  - CRUD шагов урока (`/lessons/{lesson_id}/steps`)
- Backend API для ученика:
  - получить текущее состояние урока: `GET /lessons/{lesson_id}/learn`
  - начать урок: `POST /lessons/{lesson_id}/start`
  - перейти к следующему шагу: `POST /lessons/{lesson_id}/next`
- Повторное открытие урока подхватывает сохранённый прогресс.
- После прохождения последнего шага урок получает статус `completed`.
- Frontend:
  - новая страница урока `/lessons/:lessonId`
  - режим учителя: управление шагами урока
  - режим ученика: последовательное прохождение шага за шагом
  - отображение текущего шага с текстом и базовыми медиа-блоками (`image`, `video`)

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

## Ручная проверка этапа 6
1. Зарегистрировать учителя и ученика.
2. Под учителем создать курс/модуль/урок в статусе `published`.
3. В структуре курса открыть урок (`/lessons/:lessonId`) под учителем.
4. Добавить несколько шагов урока (разные `order`, типы `text/image/video`).
5. Под учеником открыть этот же урок.
6. Нажать `Начать урок` и пройти шаги кнопкой `Следующий шаг`.
7. Обновить страницу во время прохождения: текущий шаг должен сохраниться.
8. Дойти до конца и убедиться, что появляется статус завершения (`Урок завершён`).
