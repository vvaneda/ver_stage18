export type ContentStatus = "draft" | "published";
export type StepBlockType = "text" | "image" | "video" | "scratch";
export type ScratchTaskType = "scratch_structural" | "scratch_creative";
export type MediaSize = "small" | "medium" | "large";

export type ScratchValidationRules = {
  required_blocks: string[];
  required_events: string[];
  require_loop: boolean;
};

export type Course = {
  id: number;
  title: string;
  description: string | null;
  banner_url?: string | null;
  status: ContentStatus;
  author_id: number;
};

export type Lesson = {
  id: number;
  title: string;
  description: string | null;
  order: number;
  status: ContentStatus;
  completed_steps_count?: number | null;
  total_steps?: number | null;
  is_completed?: boolean | null;
  is_unlocked?: boolean | null;
  progress_percent?: number | null;
};

export type LessonStep = {
  id: number;
  lesson_id: number;
  title: string | null;
  block_type: StepBlockType;
  content: string;
  scratch_task_type: ScratchTaskType | null;
  scratch_rules: ScratchValidationRules | null;
  media_url: string | null;
  media_size: MediaSize;
  order: number;
};

export type LessonLearnState = {
  lesson_id: number;
  lesson_title: string;
  total_steps: number;
  total_items: number;
  status: "not_started" | "in_progress" | "completed";
  current_step_index: number;
  completed_steps_count: number;
  completed_items_count: number;
  total_quizzes: number;
  completed_quizzes_count: number;
  progress_percent: number;
  task_progress_percent: number;
  current_item_type: "step" | "quiz" | null;
  current_item_id: number | null;
  current_step: LessonStep | null;
  current_quiz: LessonQuizStudent | null;
  steps: LessonStep[];
};

export type LessonMeta = {
  id: number;
  title: string;
};

export type QuizOptionTeacher = {
  id: number;
  text: string;
  is_correct: boolean;
  order: number;
};

export type LessonQuizTeacher = {
  id: number;
  lesson_id: number;
  question: string;
  hint: string | null;
  image_url?: string | null;
  order: number;
  options: QuizOptionTeacher[];
};

export type QuizOptionStudent = {
  id: number;
  text: string;
  order: number;
};

export type LessonQuizStudent = {
  id: number;
  lesson_id: number;
  question: string;
  hint: string | null;
  image_url?: string | null;
  order: number;
  options: QuizOptionStudent[];
  attempts_count: number;
  passed: boolean;
  last_result: "correct" | "incorrect" | null;
  last_selected_option_id: number | null;
  last_selected_option_ids?: number[];
  correct_option_id: number | null;
  correct_option_ids?: number[] | null;
};

export type LessonProgressPayload = {
  lesson_id: number;
  status: "in_progress" | "completed";
  current_step_index: number;
  completed_steps_count: number;
  completed_quizzes_count: number;
  progress_percent: number;
  total_steps: number;
  total_quizzes: number;
  completed: boolean;
};

export type LessonQuizSubmitResult = {
  quiz_id: number;
  correct: boolean;
  attempt_number: number;
  attempts_count: number;
  passed: boolean;
  message: string;
  hint: string | null;
  lesson_progress: LessonProgressPayload;
};

export type CourseModule = {
  id: number;
  title: string;
  description: string | null;
  order: number;
  status: ContentStatus;
  lessons: Lesson[];
};

export type CourseStructure = Course & {
  progress_percent?: number | null;
  completed_lessons_count?: number | null;
  total_lessons_count?: number | null;
  modules: CourseModule[];
};
