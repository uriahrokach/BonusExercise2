import type { components } from "../api/schema";

export type ExerciseContent = components["schemas"]["RunExercise"]["content"];
export type ExerciseResponse = components["schemas"]["AnswerInput"]["response"];
export type ExerciseType = ExerciseContent["type"];

export interface ExerciseProps<T extends ExerciseType = ExerciseType> {
  content: Extract<ExerciseContent, { type: T }>;
  /** Called with the response, or with null while it is incomplete. */
  onChange: (response: ExerciseResponse | null) => void;
  /** The right response. Set once the learner has answered, which ends the exercise. */
  solution: Extract<ExerciseResponse, { type: T }> | null;
}
