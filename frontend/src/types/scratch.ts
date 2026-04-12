export type ScratchProjectResponse = {
  lesson_id: number;
  lesson_step_id: number;
  student_id: number;
  source: "saved" | "template";
  project_json: Record<string, unknown>;
  created_at?: string | null;
  updated_at?: string | null;
};

export type ScratchProjectSaveRequest = {
  project_json: Record<string, unknown>;
};

export type ScratchSubmissionStatus = "draft" | "submitted" | "checked";
export type ScratchSubmissionResult = "pass" | "fail" | "needs_review";

export type ScratchValidationSummary = {
  passed: boolean;
  errors: string[];
  required_blocks: string[];
  required_events: string[];
  require_loop: boolean;
  found_blocks: string[];
};

export type ScratchSubmissionResponse = {
  id: number;
  user_id: number;
  task_id: number;
  status: ScratchSubmissionStatus;
  result: ScratchSubmissionResult | null;
  feedback: string | null;
  score?: number | null;
  reviewed_by_id?: number | null;
  reviewed_at?: string | null;
  attempt_number?: number | null;
  created_at: string;
  validation?: ScratchValidationSummary | null;
};

export type ScratchSubmissionTeacherListItem = {
  id: number;
  attempt_number: number;
  user_id: number;
  student_name: string;
  group_id: number | null;
  group_name: string | null;
  lesson_id: number;
  lesson_title: string;
  task_id: number;
  task_title: string;
  status: ScratchSubmissionStatus;
  result: ScratchSubmissionResult | null;
  score: number | null;
  created_at: string;
  reviewed_at: string | null;
};

export type ScratchSubmissionTeacherDetail = {
  id: number;
  attempt_number: number;
  user_id: number;
  student_name: string;
  student_email: string;
  group_id: number | null;
  group_name: string | null;
  lesson_id: number;
  lesson_title: string;
  task_id: number;
  task_title: string;
  task_content?: string | null;
  task_type: string | null;
  status: ScratchSubmissionStatus;
  result: ScratchSubmissionResult | null;
  score: number | null;
  feedback: string | null;
  reviewed_by_id: number | null;
  reviewed_by_name: string | null;
  project_data: Record<string, unknown>;
  created_at: string;
  reviewed_at: string | null;
};

export type ScratchSubmissionHistoryResponse = {
  task_id: number;
  user_id: number;
  attempts: ScratchSubmissionResponse[];
};
