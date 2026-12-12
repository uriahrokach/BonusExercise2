import { useState } from "react";

import { FIELD_STYLE } from "../components/fieldStyle";
import { Question } from "./Question";
import type { ExerciseProps } from "./types";

const EMPTY_BOX = "\\boxed{\\phantom{000}}";

export function FillBlank({ content, onChange, solution }: ExerciseProps<"fill_blank">) {
  const [text, setText] = useState("");

  function change(next: string) {
    setText(next);
    onChange(next.trim() ? { type: "fill_blank", text: next } : null);
  }

  return (
    <>
      <Question>{showBlank(content.text)}</Question>
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        <span dir="ltr">Your answer</span>
        <input
          value={text}
          onChange={(event) => change(event.target.value)}
          disabled={solution !== null}
          maxLength={200}
          dir="auto"
          autoComplete="off"
          autoCapitalize="none"
          placeholder="5!, 1/20, 0.05"
          className={FIELD_STYLE}
        />
      </label>
    </>
  );
}

/** Draw the blank as an empty box, which is itself a formula. */
function showBlank(text: string): string {
  const [before = "", after = ""] = text.split("___");
  const isInsideFormula = before.split("$").length % 2 === 0;
  if (isInsideFormula) return before + EMPTY_BOX + after;
  // "$x =$ ___" becomes one formula. Otherwise Hebrew would put the box before the x.
  return `${before}$${EMPTY_BOX}$${after}`
    .replace(/([=+\-<>])\$\s*\$(?=\\boxed)/, "$1")
    .replace(/(\\boxed\S*)\$\s*\$(?=\s*[=+\-<>])/, "$1");
}
