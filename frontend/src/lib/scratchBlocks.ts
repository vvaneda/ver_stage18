export type ScratchBlockOption = {
  opcode: string;
  label: string;
  category: string;
  isEvent?: boolean;
};

export const SCRATCH_BLOCK_OPTIONS: ScratchBlockOption[] = [
  { opcode: "event_whenflagclicked", label: "Когда нажали на зелёный флаг", category: "События", isEvent: true },
  { opcode: "event_whenkeypressed", label: "Когда нажата клавиша", category: "События", isEvent: true },
  { opcode: "event_whenthisspriteclicked", label: "Когда спрайт нажат", category: "События", isEvent: true },
  { opcode: "event_whenstageclicked", label: "Когда сцена нажата", category: "События", isEvent: true },
  { opcode: "event_whenbroadcastreceived", label: "Когда я получу сообщение", category: "События", isEvent: true },
  { opcode: "event_broadcast", label: "Передать сообщение", category: "События", isEvent: true },
  { opcode: "event_broadcastandwait", label: "Передать сообщение и ждать", category: "События", isEvent: true },

  { opcode: "motion_movesteps", label: "Идти шагов", category: "Движение" },
  { opcode: "motion_turnright", label: "Повернуть вправо", category: "Движение" },
  { opcode: "motion_turnleft", label: "Повернуть влево", category: "Движение" },
  { opcode: "motion_goto", label: "Перейти в", category: "Движение" },
  { opcode: "motion_gotoxy", label: "Перейти в x y", category: "Движение" },
  { opcode: "motion_glideto", label: "Плыть к", category: "Движение" },
  { opcode: "motion_glidesecstoxy", label: "Плыть секунд в x y", category: "Движение" },
  { opcode: "motion_pointindirection", label: "Смотреть в направлении", category: "Движение" },
  { opcode: "motion_pointtowards", label: "Смотреть на", category: "Движение" },
  { opcode: "motion_changexby", label: "Изменить x на", category: "Движение" },
  { opcode: "motion_setx", label: "Установить x", category: "Движение" },
  { opcode: "motion_changeyby", label: "Изменить y на", category: "Движение" },
  { opcode: "motion_sety", label: "Установить y", category: "Движение" },
  { opcode: "motion_ifonedgebounce", label: "Если край, оттолкнуться", category: "Движение" },
  { opcode: "motion_setrotationstyle", label: "Стиль вращения", category: "Движение" },

  { opcode: "looks_sayforsecs", label: "Сказать секунд", category: "Внешний вид" },
  { opcode: "looks_say", label: "Сказать", category: "Внешний вид" },
  { opcode: "looks_thinkforsecs", label: "Думать секунд", category: "Внешний вид" },
  { opcode: "looks_think", label: "Думать", category: "Внешний вид" },
  { opcode: "looks_switchcostumeto", label: "Сменить костюм на", category: "Внешний вид" },
  { opcode: "looks_nextcostume", label: "Следующий костюм", category: "Внешний вид" },
  { opcode: "looks_switchbackdropto", label: "Сменить фон на", category: "Внешний вид" },
  { opcode: "looks_nextbackdrop", label: "Следующий фон", category: "Внешний вид" },
  { opcode: "looks_changesizeby", label: "Изменить размер на", category: "Внешний вид" },
  { opcode: "looks_setsizeto", label: "Установить размер", category: "Внешний вид" },
  { opcode: "looks_changeeffectby", label: "Изменить эффект на", category: "Внешний вид" },
  { opcode: "looks_seteffectto", label: "Установить эффект", category: "Внешний вид" },
  { opcode: "looks_cleargraphiceffects", label: "Убрать графические эффекты", category: "Внешний вид" },
  { opcode: "looks_show", label: "Показаться", category: "Внешний вид" },
  { opcode: "looks_hide", label: "Спрятаться", category: "Внешний вид" },

  { opcode: "sound_play", label: "Играть звук", category: "Звук" },
  { opcode: "sound_playuntildone", label: "Играть звук до конца", category: "Звук" },
  { opcode: "sound_stopallsounds", label: "Остановить все звуки", category: "Звук" },
  { opcode: "sound_changeeffectby", label: "Изменить эффект звука на", category: "Звук" },
  { opcode: "sound_seteffectto", label: "Установить эффект звука", category: "Звук" },
  { opcode: "sound_cleareffects", label: "Убрать звуковые эффекты", category: "Звук" },
  { opcode: "sound_changevolumeby", label: "Изменить громкость на", category: "Звук" },
  { opcode: "sound_setvolumeto", label: "Установить громкость", category: "Звук" },

  { opcode: "control_wait", label: "Ждать секунд", category: "Управление" },
  { opcode: "control_repeat", label: "Повторить", category: "Управление" },
  { opcode: "control_forever", label: "Всегда", category: "Управление" },
  { opcode: "control_if", label: "Если", category: "Управление" },
  { opcode: "control_if_else", label: "Если иначе", category: "Управление" },
  { opcode: "control_wait_until", label: "Ждать пока", category: "Управление" },
  { opcode: "control_repeat_until", label: "Повторять пока не", category: "Управление" },
  { opcode: "control_stop", label: "Остановить", category: "Управление" },
  { opcode: "control_create_clone_of", label: "Создать клон", category: "Управление" },
  { opcode: "control_delete_this_clone", label: "Удалить этот клон", category: "Управление" },
  { opcode: "control_start_as_clone", label: "Когда я начинаюсь как клон", category: "Управление" },

  { opcode: "sensing_touchingobject", label: "Касается объекта?", category: "Сенсоры" },
  { opcode: "sensing_touchingcolor", label: "Касается цвета?", category: "Сенсоры" },
  { opcode: "sensing_coloristouchingcolor", label: "Цвет касается цвета?", category: "Сенсоры" },
  { opcode: "sensing_distanceto", label: "Расстояние до", category: "Сенсоры" },
  { opcode: "sensing_askandwait", label: "Спросить и ждать", category: "Сенсоры" },
  { opcode: "sensing_answer", label: "Ответ", category: "Сенсоры" },
  { opcode: "sensing_keypressed", label: "Клавиша нажата?", category: "Сенсоры" },
  { opcode: "sensing_mousedown", label: "Мышь нажата?", category: "Сенсоры" },
  { opcode: "sensing_mousex", label: "Мышь x", category: "Сенсоры" },
  { opcode: "sensing_mousey", label: "Мышь y", category: "Сенсоры" },
  { opcode: "sensing_loudness", label: "Громкость", category: "Сенсоры" },
  { opcode: "sensing_timer", label: "Таймер", category: "Сенсоры" },
  { opcode: "sensing_resettimer", label: "Сбросить таймер", category: "Сенсоры" },

  { opcode: "operator_add", label: "Сложить", category: "Операторы" },
  { opcode: "operator_subtract", label: "Вычесть", category: "Операторы" },
  { opcode: "operator_multiply", label: "Умножить", category: "Операторы" },
  { opcode: "operator_divide", label: "Разделить", category: "Операторы" },
  { opcode: "operator_random", label: "Случайное от до", category: "Операторы" },
  { opcode: "operator_gt", label: "Больше чем", category: "Операторы" },
  { opcode: "operator_lt", label: "Меньше чем", category: "Операторы" },
  { opcode: "operator_equals", label: "Равно", category: "Операторы" },
  { opcode: "operator_and", label: "И", category: "Операторы" },
  { opcode: "operator_or", label: "ИЛИ", category: "Операторы" },
  { opcode: "operator_not", label: "НЕ", category: "Операторы" },
  { opcode: "operator_join", label: "Склеить", category: "Операторы" },
  { opcode: "operator_letter_of", label: "Буква в", category: "Операторы" },
  { opcode: "operator_length", label: "Длина", category: "Операторы" },
  { opcode: "operator_contains", label: "Содержит", category: "Операторы" },
  { opcode: "operator_mod", label: "Остаток от деления", category: "Операторы" },
  { opcode: "operator_round", label: "Округлить", category: "Операторы" },

  { opcode: "data_setvariableto", label: "Установить переменную", category: "Переменные" },
  { opcode: "data_changevariableby", label: "Изменить переменную на", category: "Переменные" },
  { opcode: "data_showvariable", label: "Показать переменную", category: "Переменные" },
  { opcode: "data_hidevariable", label: "Скрыть переменную", category: "Переменные" },
  { opcode: "data_addtolist", label: "Добавить в список", category: "Списки" },
  { opcode: "data_deleteoflist", label: "Удалить из списка", category: "Списки" },
  { opcode: "data_deletealloflist", label: "Очистить список", category: "Списки" },
  { opcode: "data_insertatlist", label: "Вставить в список", category: "Списки" },
  { opcode: "data_replaceitemoflist", label: "Заменить в списке", category: "Списки" },
  { opcode: "data_itemoflist", label: "Элемент списка", category: "Списки" },
  { opcode: "data_lengthoflist", label: "Длина списка", category: "Списки" },
  { opcode: "data_listcontainsitem", label: "Список содержит?", category: "Списки" },
];

const BLOCK_LABEL_MAP = new Map(SCRATCH_BLOCK_OPTIONS.map((item) => [item.opcode, item.label]));
const EVENT_SET = new Set(SCRATCH_BLOCK_OPTIONS.filter((item) => item.isEvent).map((item) => item.opcode));

export const SCRATCH_BLOCK_GROUPS = SCRATCH_BLOCK_OPTIONS.reduce<Record<string, ScratchBlockOption[]>>((acc, item) => {
  if (!acc[item.category]) {
    acc[item.category] = [];
  }
  acc[item.category].push(item);
  return acc;
}, {});

export function getScratchBlockLabel(opcode: string): string {
  return BLOCK_LABEL_MAP.get(opcode) ?? opcode;
}

export function isScratchEventOpcode(opcode: string): boolean {
  return EVENT_SET.has(opcode);
}
