export type StudentTaskProgressItem = {
  unit_id: string;
  task_id: number;
  lesson_id: number;
  lesson_title: string;
  task_title: string;
  task_type: string;
  status: "не начато" | "в процессе" | "отправлено" | "проверяется" | "выполнено" | "попробуй еще" | string;
  xp_earned: number;
  max_xp: number;
};

export type StudentAchievement = {
  key: string;
  group_key?: string | null;
  level?: number | null;
  title: string;
  icon: string;
  description: string;
  current_value?: number | null;
  target_value?: number | null;
  metric_unit?: string | null;
  unlocked: boolean;
};

export type StudentGamificationResponse = {
  total_tasks: number;
  completed_tasks: number;
  progress_percent: number;
  level: number;
  total_xp: number;
  spent_xp: number;
  available_xp: number;
  effective_xp: number;
  current_level_xp: number;
  next_level_xp: number;
  tasks: StudentTaskProgressItem[];
  achievements: StudentAchievement[];
  motivational_message: string;
};
