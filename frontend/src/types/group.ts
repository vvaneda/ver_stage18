export type TeacherGroup = {
  id: number;
  name: string;
  join_code: string;
  assigned_course_id?: number | null;
  assigned_course_title?: string | null;
  assigned_course_banner_url?: string | null;
};

export type StudentGroupInfo = {
  group: TeacherGroup | null;
};

export type GroupMember = {
  id: number;
  email: string;
  full_name: string | null;
  student_grade: number | null;
};

export type GroupWithMembers = {
  id: number;
  name: string;
  join_code: string;
  students: GroupMember[];
};

export type GroupStudentCourseProgress = {
  course_id: number;
  course_title: string;
  progress_percent: number;
  completed_lessons_count: number;
  total_lessons_count: number;
};

export type GroupStudentProgress = {
  student_id: number;
  student_email: string;
  student_name: string | null;
  average_progress_percent: number;
  courses: GroupStudentCourseProgress[];
};

export type GroupProgressSummary = {
  group_id: number;
  group_name: string;
  students_count: number;
  group_average_progress_percent: number;
  students: GroupStudentProgress[];
};
