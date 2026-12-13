import type { ReactNode } from "react";

import { MathText } from "../components/MathText";

const STYLES = {
  idle: "border-border bg-surface",
  selected: "border-ink bg-background",
  right: "animate-bump border-correct bg-correct-soft text-correct-text",
  wrong: "animate-shake border-primary bg-primary-soft",
};

interface OptionButtonProps {
  text: string;
  isSelected: boolean;
  /** Whether this option belongs to the right response. Unknown before answering. */
  isRight?: boolean;
  badge?: ReactNode;
  onClick: () => void;
}

export function OptionButton({ text, isSelected, isRight, badge, onClick }: OptionButtonProps) {
  return (
    <button
      type="button"
      aria-pressed={isSelected}
      disabled={isRight !== undefined}
      onClick={onClick}
      className={`flex min-h-11 w-full items-center gap-2.5 rounded-xl border-2 px-3 py-2.5 text-start text-sm font-medium ${STYLES[getLook(isSelected, isRight)]}`}
    >
      {badge}
      <span className="min-w-0">
        <MathText>{text}</MathText>
      </span>
    </button>
  );
}

function getLook(isSelected: boolean, isRight?: boolean): keyof typeof STYLES {
  if (isRight) return "right";
  if (!isSelected) return "idle";
  return isRight === undefined ? "selected" : "wrong";
}

export function NumberBadge({ children }: { children: number }) {
  return (
    <span className="flex size-5.5 shrink-0 items-center justify-center rounded-full bg-ink text-xs font-bold text-surface">
      {children}
    </span>
  );
}
