import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";

import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { useCurrentCourse } from "../courses/queries";
import { findStrength, formatDue, type Idea, reviewQuery, type Strength } from "./queries";
import { BoxMeter, STRENGTH_COLORS } from "./Strength";

const STRENGTHS: Strength[] = ["Needs work", "Learning", "Strong"];
const SECONDS_PER_EXERCISE = 40;
const RIGHT_FIRST_TIME_XP = 5;
const FINISH_XP = 10;

export function ReviewPage({ courseId }: { courseId: string }) {
  const { data, isError } = useQuery(reviewQuery(courseId));
  if (isError) return <ErrorMessage>Couldn't load your review.</ErrorMessage>;
  if (!data) return null;
  if (data.ideas.length === 0) {
    return (
      <section className="flex flex-col gap-2 rounded-2xl border border-border bg-surface p-5">
        <h1 className="font-heading text-xl font-bold">Nothing to review yet</h1>
        <p className="text-sm text-muted">
          Finish a lesson and its ideas come back here, spaced out so they stick.
        </p>
      </section>
    );
  }

  return (
    <div className="flex flex-col gap-6 pb-4">
      {data.exercises > 0 ? (
        <section className="flex flex-col gap-1.5 rounded-2xl bg-primary p-5 text-surface">
          <p className="text-xs font-bold tracking-wide text-orange-200 uppercase">Due today</p>
          <h1 className="font-heading text-2xl font-bold">
            {data.exercises} {data.exercises === 1 ? "exercise" : "exercises"} from {data.due_ideas}{" "}
            {data.due_ideas === 1 ? "lesson" : "lessons"}
          </h1>
          <p className="text-sm text-orange-100">
            About {Math.max(1, Math.round((data.exercises * SECONDS_PER_EXERCISE) / 60))} minutes ·
            up to {data.exercises * RIGHT_FIRST_TIME_XP + FINISH_XP} XP · keeps your streak
          </p>
          <Link
            to="/courses/$courseId/review/play"
            params={{ courseId }}
            className="mt-2 flex min-h-12 items-center justify-center rounded-xl bg-surface font-heading font-bold text-primary uppercase"
          >
            Start review
          </Link>
        </section>
      ) : (
        <section className="flex flex-col gap-1 rounded-2xl bg-correct-soft p-5 text-correct-text">
          <h1 className="font-heading text-2xl font-bold">All caught up</h1>
          <p className="text-sm">
            Next review: {formatDue(data.next_due_at).toLowerCase()}. You can practise your
            weakest lessons now; it earns no XP.
          </p>
          <Link
            to="/courses/$courseId/review/play"
            params={{ courseId }}
            className="mt-2 flex min-h-12 items-center justify-center rounded-xl bg-correct font-heading font-bold text-surface uppercase"
          >
            Practise anyway
          </Link>
        </section>
      )}
      <section className="flex flex-col gap-4">
        <h2 className="font-heading text-lg font-bold">Your lessons</h2>
        {STRENGTHS.map((strength) => (
          <StrengthGroup
            key={strength}
            strength={strength}
            ideas={data.ideas.filter((idea) => findStrength(idea.box) === strength)}
          />
        ))}
        <p className="text-xs text-muted">Lessons show up here once you finish them.</p>
      </section>
    </div>
  );
}

function StrengthGroup({ strength, ideas }: { strength: Strength; ideas: Idea[] }) {
  const isHebrew = useCurrentCourse()?.language === "he";
  if (ideas.length === 0) return null;
  return (
    <div className="flex flex-col gap-1.5">
      <h3 className="flex items-center gap-2 text-xs font-bold tracking-wide text-muted uppercase">
        <span className={`size-2.5 rounded-full bg-current ${STRENGTH_COLORS[strength]}`} />
        {strength}
      </h3>
      <ul className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
        {ideas.map((idea) => (
          <li key={idea.lesson_id} className="flex min-h-14 items-center gap-3 py-2 text-sm">
            <BoxMeter box={idea.box} />
            <span
              className={`w-20 shrink-0 text-xs ${idea.is_due ? "font-bold text-primary" : "text-muted"}`}
            >
              {idea.is_due ? "Today" : formatDue(idea.due_at)}
            </span>
            <span dir={isHebrew ? "rtl" : "ltr"} className="min-w-0 flex-1 font-semibold">
              <MathText>{idea.goal}</MathText>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
