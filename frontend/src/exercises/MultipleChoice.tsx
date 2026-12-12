import { useState } from "react";

import { OptionButton } from "./OptionButton";
import { Question } from "./Question";
import type { ExerciseProps } from "./types";

export function MultipleChoice({ content, onChange, solution }: ExerciseProps<"multiple_choice">) {
  const [chosen, setChosen] = useState<number[]>([]);

  function toggle(option: number) {
    const next = chosen.includes(option)
      ? chosen.filter((item) => item !== option)
      : [...chosen, option];
    setChosen(next);
    onChange(next.length > 0 ? { type: "multiple_choice", chosen: next } : null);
  }

  return (
    <>
      <Question>{content.question}</Question>
      <div className="flex flex-col gap-2">
        {content.options.map((option, index) => (
          <OptionButton
            key={index}
            text={option}
            isSelected={chosen.includes(index)}
            isRight={solution?.chosen.includes(index)}
            onClick={() => toggle(index)}
          />
        ))}
      </div>
    </>
  );
}
