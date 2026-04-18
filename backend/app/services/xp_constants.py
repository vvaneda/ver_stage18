MAX_LEVEL = 10
BASE_XP_REQUIRED = 100
LEVEL_XP_STEP = 50


def xp_required_for_level(level: int) -> int:
    safe_level = max(1, int(level))
    return BASE_XP_REQUIRED + (safe_level - 1) * LEVEL_XP_STEP


def xp_spent_for_completed_levels(level: int) -> int:
    # Сумма порогов всех завершенных уровней: 1..(level-1)
    completed = max(0, int(level) - 1)
    if completed == 0:
        return 0
    return completed * (2 * BASE_XP_REQUIRED + (completed - 1) * LEVEL_XP_STEP) // 2
