import { BOXES, findStrength, type Strength } from "./queries";

export const STRENGTH_COLORS: Record<Strength, string> = {
  "Needs work": "text-primary",
  Learning: "text-social",
  Strong: "text-correct",
};

/** Five bars, one per box, filled up to the lesson's box. */
export function BoxMeter({ box }: { box: number }) {
  return (
    <span
      role="img"
      aria-label={`Box ${box} of ${BOXES}`}
      className={`flex shrink-0 gap-0.75 ${STRENGTH_COLORS[findStrength(box)]}`}
    >
      {Array.from({ length: BOXES }, (_, index) => (
        <span
          key={index}
          className={`h-3.5 w-2 rounded-xs ${index < box ? "bg-current" : "bg-border"}`}
        />
      ))}
    </span>
  );
}

export function StrengthTag({ box }: { box: number }) {
  const strength = findStrength(box);
  return (
    <span
      className={`rounded-full bg-background px-2.5 py-0.5 text-xs font-bold ${STRENGTH_COLORS[strength]}`}
    >
      {strength}
    </span>
  );
}
