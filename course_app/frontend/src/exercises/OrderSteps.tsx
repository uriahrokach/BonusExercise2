import { useState } from "react";

import { NumberBadge, OptionButton } from "./OptionButton";
import { Question } from "./Question";
import type { ExerciseProps } from "./types";

export function OrderSteps({ content, onChange, solution }: ExerciseProps<"order_steps">) {
  const [order, setOrder] = useState<number[]>([]);
  const unused = content.steps.map((_, step) => step).filter((step) => !order.includes(step));

  function change(next: number[]) {
    setOrder(next);
    onChange(next.length === content.steps.length ? { type: "order_steps", order: next } : null);
  }

  return (
    <>
      <Question>{content.instruction}</Question>
      <ol
        aria-label={solution ? "The right order" : "Your order"}
        className="flex min-h-24 flex-col gap-2 rounded-2xl border-2 border-dashed border-border p-2.5"
      >
        {order.length === 0 && (
          <li dir="ltr" className="m-auto text-sm text-muted">
            Tap the steps below in order
          </li>
        )}
        {(solution?.order ?? order).map((step, position) => (
          <li key={step} className="animate-pop">
            <OptionButton
              text={content.steps[step] ?? ""}
              badge={<NumberBadge>{position + 1}</NumberBadge>}
              isSelected
              isRight={solution ? order[position] === step : undefined}
              onClick={() => change(order.filter((item) => item !== step))}
            />
          </li>
        ))}
      </ol>
      <div className="flex flex-col gap-2">
        {unused.map((step) => (
          <OptionButton
            key={step}
            text={content.steps[step] ?? ""}
            isSelected={false}
            onClick={() => change([...order, step])}
          />
        ))}
      </div>
    </>
  );
}
