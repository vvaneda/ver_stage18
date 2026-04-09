export type TeacherGroup = {
  id: number;
  name: string;
  join_code: string;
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
