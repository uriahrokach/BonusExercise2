import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import type { components } from "../../api/schema";
import { Button } from "../../components/Button";
import { MathText } from "../../components/MathText";
import { useCurrentCourse } from "../courses/queries";
import { statsQuery } from "../learning/queries";
import { findStrength, formatDue } from "./queries";
import { StrengthTag } from "./Strength";

interface ReviewResultProps {
  courseId: string;
  result: components["schemas"]["RunResult"];
}

export function ReviewResult({ courseId, result }: ReviewResultProps) {
  const navigate = useNavigate();
  const isHebrew = useCurrentCourse()?.language === "he";
  const { data: stats } = useQuery(statsQuery);

  return (
    <>
      <main className="flex flex-1 flex-col gap-4 overflow-y-auto p-5 pt-8">
        <p className="text-center text-xs font-bold tracking-wide text-primary uppercase">
          {result.is_practice ? "Practice done" : "Review done"}
        </p>
        {!result.is_practice && (
          <p className="animate-pop text-center font-heading text-5xl font-bold text-xp">
            +{result.xp} XP
          </p>
        )}
        <p className="animate-enter text-center text-muted [animation-delay:80ms]">
          {result.right_first_time} of {result.exercises} right the first time
        </p>
        {stats && (
          <p className="animate-enter self-center rounded-full bg-primary-soft px-3.5 py-1.5 text-sm font-bold text-primary [animation-delay:160ms]">
            {stats.streak} {stats.streak === 1 ? "day" : "days"} in a row
          </p>
        )}
        <ul className="animate-enter flex flex-col gap-2 [animation-delay:240ms]">
          {result.moves.map((move) => (
            <li
              key={move.lesson_goal}
              className="flex flex-col gap-1.5 rounded-2xl border border-border px-3.5 py-2.5"
            >
              <span dir={isHebrew ? "rtl" : "ltr"} className="text-sm font-semibold">
                <MathText>{move.lesson_goal}</MathText>
              </span>
              <span className="flex items-center justify-between gap-2 text-xs text-muted">
                <span className="flex items-center gap-1.5">
                  <StrengthTag box={move.box_before} />
                  {findStrength(move.box_after) !== findStrength(move.box_before) && (
                    <>
                      <span aria-label="to">→</span>
                      <StrengthTag box={move.box_after} />
                    </>
                  )}
                </span>
                <span>
                  {move.box_after === 1 ? "Again " : "Next "}
                  {formatDue(move.due_at).toLowerCase()}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </main>
      <footer className="flex flex-col p-5">
        <Button onClick={() => navigate({ to: "/courses/$courseId/review", params: { courseId } })}>
          Back to review
        </Button>
      </footer>
    </>
  );
}
