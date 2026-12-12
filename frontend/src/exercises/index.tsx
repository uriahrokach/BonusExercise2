import type { ComponentType } from "react";

import { FillBlank } from "./FillBlank";
import { MatchPairs } from "./MatchPairs";
import { MultipleChoice } from "./MultipleChoice";
import { OrderSteps } from "./OrderSteps";
import { TrueFalse } from "./TrueFalse";
import type { ExerciseProps, ExerciseType } from "./types";

const COMPONENTS: { [T in ExerciseType]: ComponentType<ExerciseProps<T>> } = {
  multiple_choice: MultipleChoice,
  true_false: TrueFalse,
  match_pairs: MatchPairs,
  fill_blank: FillBlank,
  order_steps: OrderSteps,
};

export const TYPE_LABELS: Record<ExerciseType, string> = {
  multiple_choice: "Choose every right answer",
  true_false: "True or false",
  match_pairs: "Match the pairs",
  fill_blank: "Fill the blank",
  order_steps: "Order the steps",
};

export function Exercise(props: ExerciseProps) {
  // Looked up by the content's own type, so the props always fit the component.
  const Component = COMPONENTS[props.content.type] as ComponentType<ExerciseProps>;
  return <Component {...props} />;
}
