export type StudentBadgeItem = {
  code: string;
  title: string;
  description: string;
  icon: string;
  awarded_at: string;
};

export type StudentAchievementsResponse = {
  badges: StudentBadgeItem[];
};

export type StudentStreakResponse = {
  current_streak: number;
  longest_streak: number;
  last_activity_date: string | null;
};

export type StudentBadgePopupResponse = {
  items: StudentBadgeItem[];
};
