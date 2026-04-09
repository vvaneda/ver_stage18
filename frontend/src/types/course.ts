export type ContentStatus = "draft" | "published";
export type StepBlockType = "text" | "image" | "video";
export type MediaSize = "small" | "medium" | "large";

export type Course = {
  id: number;
  title: string;
  description: string | null;
  status: ContentStatus;
  author_id: number;
};

export type Lesson = {
  id: number;
  title: string;
  description: string | null;
  order: number;
  status: ContentStatus;
};

export type LessonStep = {
  id: number;
  lesson_id: number;
  title: string | null;
  block_type: StepBlockType;
  content: string;
  media_url: string | null;
  media_size: MediaSize;
  order: number;
};

export type LessonLearnState = {
  lesson_id: number;
  lesson_title: string;
  total_steps: number;
  status: "not_started" | "in_progress" | "completed";
  current_step_index: number;
  completed_steps_count: number;
  current_step: LessonStep | null;
  steps: LessonStep[];
};

export type LessonMeta = {
  id: number;
  title: string;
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
  modules: CourseModule[];
};
