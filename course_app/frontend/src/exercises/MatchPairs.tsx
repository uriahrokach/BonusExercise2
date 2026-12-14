import { useState } from "react";

import { NumberBadge, OptionButton } from "./OptionButton";
import { Question } from "./Question";
import type { ExerciseProps } from "./types";

export function MatchPairs({ content, onChange, solution }: ExerciseProps<"match_pairs">) {
  // For each item on the left, the position of the partner chosen for it.
  const [matches, setMatches] = useState<(number | null)[]>(() => content.left.map(() => null));
  const [active, setActive] = useState(0);

  function match(right: number) {
    // Choosing a partner again moves it from the item that had it.
    const next = matches.map((current, left) => {
      if (left === active) return right;
      return current === right ? null : current;
    });
    setMatches(next);
    const firstEmpty = next.indexOf(null);
    if (firstEmpty !== -1) setActive(firstEmpty);
    const complete = next.filter((item) => item !== null);
    onChange(
      complete.length === next.length ? { type: "match_pairs", matches: complete } : null,
    );
  }

  return (
    <>
      <Question>{content.instruction}</Question>
      <p dir="ltr" className="text-sm text-muted">
        Tap an item, then tap its partner.
      </p>
      <div className="grid grid-cols-2 gap-2">
        <div className="flex flex-col gap-2">
          {content.left.map((text, left) => (
            <OptionButton
              key={left}
              text={text}
              badge={<NumberBadge>{left + 1}</NumberBadge>}
              isSelected={active === left || solution !== null}
              isRight={solution ? solution.matches[left] === matches[left] : undefined}
              onClick={() => setActive(left)}
            />
          ))}
        </div>
        <div className="flex flex-col gap-2">
          {content.right.map((text, right) => {
            // After answering, the numbers show the right pairs.
            const left = (solution?.matches ?? matches).indexOf(right);
            return (
              <OptionButton
                key={right}
                text={text}
                badge={left !== -1 && <NumberBadge>{left + 1}</NumberBadge>}
                isSelected={left !== -1}
                isRight={solution ? matches[left] === right : undefined}
                onClick={() => match(right)}
              />
            );
          })}
        </div>
      </div>
    </>
  );
}
