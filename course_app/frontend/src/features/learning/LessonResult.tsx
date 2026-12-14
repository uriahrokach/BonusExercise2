import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import type { components } from "../../api/schema";
import { Button } from "../../components/Button";
import { statsQuery } from "./queries";

interface LessonResultProps {
  courseId: string;
  result: components["schemas"]["RunResult"];
}

export function LessonResult({ courseId, result }: LessonResultProps) {
  const navigate = useNavigate();
  const { data: stats } = useQuery(statsQuery);
  const { xp, right_first_time, exercises } = result;

  return (
    <>
      <main className="flex flex-1 flex-col items-center justify-center gap-3 p-5 text-center">
        <h1 className="animate-pop font-heading text-3xl font-bold">
          {right_first_time === exercises ? "Perfect lesson!" : "Lesson complete!"}
        </h1>
        {xp > 0 && <p className="animate-pop text-4xl font-bold text-xp [animation-delay:80ms]">+{xp} XP</p>}
        <p className="animate-enter text-muted [animation-delay:160ms]">
          {right_first_time} of {exercises} right the first time
        </p>
        {stats && (
          <p className="animate-enter font-semibold text-primary [animation-delay:240ms]">
            {stats.streak} {stats.streak === 1 ? "day" : "days"} in a row
          </p>
        )}
      </main>
      <footer className="flex flex-col p-5">
        <Button onClick={() => navigate({ to: "/courses/$courseId", params: { courseId } })}>
          Continue
        </Button>
      </footer>
    </>
  );
}
