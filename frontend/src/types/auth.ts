export type UserRole = "student" | "teacher" | "admin";

export type User = {
  id: number;
  email: string;
  role: UserRole;
};

export type LoginResponse = {
  access_token: string;
  token_type: "bearer";
  user: User;
};

export type Profile = {
  id: number;
  email: string;
  role: UserRole;
  full_name: string | null;
  student_grade: number | null;
  teacher_subject: string | null;
  admin_note: string | null;
};
