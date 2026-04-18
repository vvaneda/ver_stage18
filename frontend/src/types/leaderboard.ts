export type LeaderboardEntry = {
  user_id: number;
  nickname: string;
  avatar: string;
  rank: number;
  score: number;
  xp_norm: number;
  progress_norm: number;
  activity_norm: number;
};

export type StudentLeaderboard = {
  group_id: number | null;
  group_name: string | null;
  participants_count: number;
  top_limit: number;
  top: LeaderboardEntry[];
  my_position: LeaderboardEntry | null;
  encouragement: string;
  last_calculated_at: string | null;
};

export type TeacherLeaderboard = {
  group_id: number;
  group_name: string;
  participants_count: number;
  entries: LeaderboardEntry[];
  last_calculated_at: string;
};
