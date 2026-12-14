import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { Initial } from "../../components/Initial";
import { MathText } from "../../components/MathText";
import { useCurrentCourse } from "../courses/queries";
import { challengeQuery, formatTimeLeft, type Overview } from "./queries";

const ordinal = new Intl.PluralRules("en", { type: "ordinal" });
const SUFFIXES: Record<string, string> = { one: "st", two: "nd", few: "rd", other: "th" };

export function ChallengePage({ courseId }: { courseId: string }) {
  const { data: overview, isError } = useQuery(challengeQuery(courseId));

  if (isError) return <ErrorMessage>Couldn't load the challenge.</ErrorMessage>;
  if (!overview) return null;
  return (
    <div className="flex flex-col gap-6 pb-4">
      {overview.status === "none" && (
        <Notice title="No challenge yet">
          The weekly challenge starts once the course has lessons.
        </Notice>
      )}
      {overview.status === "waiting" && (
        <Notice title="Writing this week's challenge">
          Claude is writing harder, exam-style problems on the last weeks. It takes a few
          minutes.
        </Notice>
      )}
      {overview.status === "failed" && <Failed courseId={courseId} overview={overview} />}
      {overview.status === "ready" && <Ready courseId={courseId} overview={overview} />}
      {overview.last_week && <LastWeek courseId={courseId} lastWeek={overview.last_week} />}
    </div>
  );
}

function Notice({ title, children }: { title: string; children: string }) {
  return (
    <section className="flex flex-col gap-1 rounded-2xl bg-ink p-5 text-surface">
      <p className="text-xs font-bold tracking-wide text-orange-300 uppercase">Weekly challenge</p>
      <h1 className="font-heading text-xl font-bold">{title}</h1>
      <p className="text-sm text-zinc-300">{children}</p>
    </section>
  );
}

function Failed({ courseId, overview }: { courseId: string; overview: Overview }) {
  const queryClient = useQueryClient();
  const isOwner = useCurrentCourse()?.role === "owner";
  const retry = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/courses/{course_id}/challenge/retry", {
          params: { path: { course_id: courseId } },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries(challengeQuery(courseId)),
  });

  return (
    <div className="flex flex-col gap-3">
      <Notice title="This week's challenge couldn't be written">
        {overview.error ?? "Something went wrong."}
      </Notice>
      {isOwner && (
        <Button disabled={retry.isPending} onClick={() => retry.mutate()}>
          Try again
        </Button>
      )}
      {retry.isError && <ErrorMessage>That didn't work. Try again.</ErrorMessage>}
    </div>
  );
}

function Ready({ courseId, overview }: { courseId: string; overview: Overview }) {
  const isHebrew = useCurrentCourse()?.language === "he";
  const now = useNow();
  const { entry, results, previews, problem_count: count } = overview;
  const hidden = count - previews.length;
  const isOver = entry && (entry.finished_at || Date.parse(entry.deadline) <= now);

  return (
    <>
      <section className="flex flex-col gap-2 rounded-2xl bg-ink p-5 text-surface">
        <div className="flex items-center justify-between gap-2 text-xs font-bold tracking-wide uppercase">
          <span className="text-orange-300">Weekly challenge</span>
          {overview.closes_at && (
            <span className="text-zinc-300">
              Closes in {formatTimeLeft(overview.closes_at, now)}
            </span>
          )}
        </div>
        <h1 dir={isHebrew ? "rtl" : "ltr"} className="font-heading text-2xl font-bold">
          <MathText>{overview.title ?? ""}</MathText>
        </h1>
        <p className="text-sm text-zinc-300">
          {count} exam-style problems on the last weeks. One attempt, {overview.minutes} minutes,
          partial credit for each step, double XP.
        </p>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="font-heading text-lg font-bold">What's inside</h2>
        <ol className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
          {previews.map((preview, index) => (
            <li key={index} className="flex min-h-12 items-center gap-3 text-sm">
              <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-primary-soft font-bold text-primary">
                {index + 1}
              </span>
              <span dir={isHebrew ? "rtl" : "ltr"} className="min-w-0 flex-1 font-medium">
                <MathText>{preview.title}</MathText>
              </span>
              <span className="shrink-0 text-xs text-muted">
                {preview.steps === 1 ? "1 step" : `${preview.steps} steps`}
              </span>
            </li>
          ))}
          {hidden > 0 && (
            <li className="flex min-h-12 items-center gap-3 text-sm text-muted">
              <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-background font-bold">
                ?
              </span>
              {hidden === 1 ? "1 more, revealed" : `${hidden} more, revealed`} when you start
            </li>
          )}
        </ol>
        <p className="text-xs text-muted">
          Hints are available but cost {overview.hint_cost} points each. Worked solutions open
          when the challenge closes.
        </p>
      </section>

      <section className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-2">
          <h2 className="font-heading text-lg font-bold">Done so far</h2>
          <span className="text-xs text-muted">
            {results.length} of {overview.members}
          </span>
        </div>
        {results.length === 0 ? (
          <p className="text-sm text-muted">Nobody has taken it yet.</p>
        ) : (
          <ol className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
            {results.map((result) => (
              <li
                key={result.user_id}
                className={`flex min-h-12 items-center gap-3 text-sm ${result.is_you ? "font-semibold" : ""}`}
              >
                <Initial name={result.display_name} />
                <span className="min-w-0 flex-1 truncate">
                  {result.is_you ? "You" : <bdi>{result.display_name}</bdi>}
                </span>
                <span className="font-semibold tabular-nums">{result.score}</span>
                <span className="w-14 text-end text-xs text-muted tabular-nums">
                  {result.minutes} min
                </span>
              </li>
            ))}
          </ol>
        )}
      </section>

      {isOver ? (
        <p className="rounded-2xl bg-correct-soft p-4 text-sm font-semibold text-correct-text">
          {entry.finished_at
            ? `You scored ${entry.score} and earned ${entry.xp} XP.`
            : "Your time is up. Your score shows here in a moment."}
        </p>
      ) : (
        <Link
          to="/courses/$courseId/challenges/$challengeId"
          params={{ courseId, challengeId: overview.id ?? "" }}
          className="flex min-h-12 items-center justify-center rounded-xl bg-primary font-heading font-bold text-surface uppercase"
        >
          {entry ? "Continue challenge" : "Start challenge"}
        </Link>
      )}
    </>
  );
}

function LastWeek({
  courseId,
  lastWeek,
}: {
  courseId: string;
  lastWeek: NonNullable<Overview["last_week"]>;
}) {
  return (
    <section className="flex flex-col gap-2 rounded-2xl border border-border bg-surface p-4 text-sm">
      <h2 className="font-heading text-lg font-bold">Last week</h2>
      {lastWeek.score === null || lastWeek.place === null ? (
        <p className="text-muted">You didn't take it.</p>
      ) : (
        <p>
          You scored <span className="font-bold">{lastWeek.score}</span> and placed{" "}
          {lastWeek.place}
          {SUFFIXES[ordinal.select(lastWeek.place)]} of {lastWeek.entries}.
        </p>
      )}
      <Link
        to="/courses/$courseId/challenge/$challengeId/solutions"
        params={{ courseId, challengeId: lastWeek.challenge_id }}
        className="inline-flex min-h-11 items-center font-semibold text-primary"
      >
        See the worked solutions
      </Link>
    </section>
  );
}

/** The time now, updated every minute. */
function useNow(): number {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}
