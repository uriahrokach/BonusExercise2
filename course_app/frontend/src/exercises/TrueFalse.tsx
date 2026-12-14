import { useState } from "react";

import { OptionButton } from "./OptionButton";
import { Question } from "./Question";
import type { ExerciseProps } from "./types";

export function TrueFalse({ content, onChange, solution }: ExerciseProps<"true_false">) {
  const [isTrue, setIsTrue] = useState<boolean | null>(null);
  const [reason, setReason] = useState<number | null>(null);

  function choose(nextIsTrue: boolean | null, nextReason: number | null) {
    setIsTrue(nextIsTrue);
    setReason(nextReason);
    const isComplete = nextIsTrue !== null && nextReason !== null;
    onChange(isComplete ? { type: "true_false", is_true: nextIsTrue, reason: nextReason } : null);
  }

  return (
    <>
      <Question>{content.statement}</Question>
      <div dir="ltr" className="grid grid-cols-2 gap-2">
        {[true, false].map((value) => (
          <OptionButton
            key={String(value)}
            text={value ? "True" : "False"}
            isSelected={isTrue === value}
            isRight={solution ? solution.is_true === value : undefined}
            onClick={() => choose(value, reason)}
          />
        ))}
      </div>
      {isTrue !== null && (
        <div className="flex flex-col gap-2">
          <h2 dir="ltr" className="text-sm font-semibold">
            Why?
          </h2>
          {content.reasons.map((text, index) => (
            <OptionButton
              key={index}
              text={text}
              isSelected={reason === index}
              isRight={solution ? solution.reason === index : undefined}
              onClick={() => choose(isTrue, index)}
            />
          ))}
        </div>
      )}
    </>
  );
}
