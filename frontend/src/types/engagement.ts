export type GroupStudentEngagement = {
  student_id: number;
  student_name: string | null;
  student_email: string;
  progress_percent: number;
  m_f: number;
  m_lin: number;
  category: string;
  risk_level: string;
  risk_flags: string[];
};

export type GroupEngagementDashboard = {
  group_id: number;
  group_name: string;
  window_days: number;
  students_count: number;
  average_m_f: number;
  high_risk_students: number;
  students: GroupStudentEngagement[];
};

export type EngagementComponents = {
  b: number;
  c: number;
  e: number;
  b1: number;
  b2: number;
  b3: number;
  c1: number;
  c2: number;
  c3: number;
  e1: number;
  e2: number;
  e3: number;
};

export type EngagementTrendPoint = {
  window_start: string;
  window_end: string;
  computed_at: string;
  m_f: number;
  category: string;
};

export type StudentRecentSubmission = {
  submission_id: number;
  task_id: number;
  lesson_id: number;
  status: string;
  result: string | null;
  score: number | null;
  created_at: string;
};

export type StudentRecentQuizAttempt = {
  attempt_id: number;
  lesson_id: number;
  quiz_id: number;
  is_correct: boolean;
  attempt_number: number;
  created_at: string;
};

export type StudentEngagementCard = {
  student_id: number;
  student_name: string | null;
  student_email: string;
  group_id: number;
  group_name: string;
  progress_percent: number;
  m_f: number;
  m_lin: number;
  category: string;
  category_label: string;
  components: EngagementComponents;
  risk_level: string;
  risk_flags: string[];
  interpretation: string[];
  trend: EngagementTrendPoint[];
  recent_submissions: StudentRecentSubmission[];
  recent_quiz_attempts: StudentRecentQuizAttempt[];
};
