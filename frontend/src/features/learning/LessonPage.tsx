import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { Exercise, TYPE_LABELS } from "../../exercises";
import type { ExerciseResponse } from "../../exercises/types";
import { useCurrentCourse } from "../courses/queries";
import { AnswerFeedback } from "./AnswerFeedback";
import { LessonResult } from "./LessonResult";
import { pathQuery, type Run, runQuery, statsQuery } from "./queries";

interface LessonPageProps {
  courseId: string;
  lessonId: string;
}

export function LessonPage({ courseId, lessonId }: LessonPageProps) {
  const { data: run, isError } = useQuery(runQuery(lessonId));

  return (
    <div className="mx-auto flex h-dvh max-w-md flex-col bg-surface">
      {isError && (
        <div className="flex flex-col gap-3 p-5">
          <ErrorMessage>Couldn't open this lesson.</ErrorMessage>
          <Link
            to="/courses/$courseId"
            params={{ courseId }}
            className="inline-flex min-h-11 items-center text-sm font-semibold text-primary"
          >
            Back to the course
          </Link>
        </div>
      )}
      {run && <LessonPlayer courseId={courseId} run={run} />}
    </div>
  );
}

function LessonPlayer({ courseId, run }: { courseId: string; run: Run }) {
  const queryClient = useQueryClient();
  const isHebrew = useCurrentCourse()?.language === "he";
  const [hasReadCard, setHasReadCard] = useState(false);
  // The exercises still to solve. A wrong one goes back to the end.
  const [queue, setQueue] = useState(run.exercises);
  const [turn, setTurn] = useState(0);
  const [response, setResponse] = useState<ExerciseResponse | null>(null);
  const params = { path: { run_id: run.id } };
  const answer = useMutation({
    mutationFn: (body: { exercise_id: string; response: ExerciseResponse }) =>
      unwrap(api.POST("/api/v1/runs/{run_id}/answers", { params, body })),
  });
  const finish = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/runs/{run_id}/finish", { params })),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries(pathQuery(courseId)),
        queryClient.invalidateQueries(statsQuery),
      ]),
  });
  const [current, ...rest] = queue;
  const result = answer.data;

  function goOn() {
    if (!current || !result) return;
    const next = result.is_correct ? rest : [...rest, current];
    setQueue(next);
    setTurn(turn + 1);
    setResponse(null);
    answer.reset();
    if (next.length === 0) finish.mutate();
  }

  if (finish.data) return <LessonResult courseId={courseId} result={finish.data} />;
  return (
    <>
      <LessonHeader
        courseId={courseId}
        solved={run.exercises.length - queue.length}
        total={run.exercises.length}
        isStarted={turn > 0}
      />
      <main
        dir={isHebrew ? "rtl" : "ltr"}
        className="flex flex-1 flex-col gap-4 overflow-y-auto px-5 pt-2 pb-5"
      >
        {!hasReadCard && <ConceptCard run={run} />}
        {hasReadCard && current && (
          <>
            <p dir="ltr" className="text-xs font-bold tracking-wide text-social uppercase">
              {TYPE_LABELS[current.content.type]}
            </p>
            <Exercise
              // A new turn starts without the previous answer.
              key={turn}
              content={current.content}
              onChange={setResponse}
              solution={result?.correct_response ?? null}
            />
          </>
        )}
      </main>
      {result ? (
        <AnswerFeedback result={result} isHebrew={isHebrew} onContinue={goOn} />
      ) : (
        <footer className="flex flex-col gap-3 border-t border-border p-5">
          {(answer.isError || finish.isError) && (
            <ErrorMessage>That didn't work. Try again.</ErrorMessage>
          )}
          {!hasReadCard && <Button onClick={() => setHasReadCard(true)}>Start</Button>}
          {hasReadCard && current && (
            <Button
              disabled={!response || answer.isPending}
              onClick={() => response && answer.mutate({ exercise_id: current.id, response })}
            >
              Check
            </Button>
          )}
          {!current && (
            <Button disabled={finish.isPending} onClick={() => finish.mutate()}>
              Finish
            </Button>
          )}
        </footer>
      )}
    </>
  );
}

function ConceptCard({ run }: { run: Run }) {
  return (
    <>
      <h1 className="font-heading text-xl leading-snug font-bold">
        <MathText>{run.goal}</MathText>
      </h1>
      <p className="rounded-2xl bg-background p-4 leading-relaxed whitespace-pre-line">
        <MathText>{run.concept_card}</MathText>
      </p>
    </>
  );
}

interface LessonHeaderProps {
  courseId: string;
  solved: number;
  total: number;
  isStarted: boolean;
}

function LessonHeader({ courseId, solved, total, isStarted }: LessonHeaderProps) {
  const navigate = useNavigate();

  function close() {
    if (isStarted && !window.confirm("Leave this lesson? You'll start it again next time.")) return;
    void navigate({ to: "/courses/$courseId", params: { courseId } });
  }

  return (
    <header className="flex items-center gap-3 px-5 py-3">
      <button
        type="button"
        aria-label="Close lesson"
        onClick={close}
        className="flex size-11 items-center justify-center text-muted"
      >
        <svg
          className="size-5.5"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          aria-hidden="true"
        >
          <path d="M6 6l12 12M18 6L6 18" />
        </svg>
      </button>
      <progress
        aria-label="Lesson progress"
        value={solved}
        max={total}
        className="h-3.5 flex-1 appearance-none overflow-hidden rounded-full bg-border [&::-moz-progress-bar]:bg-primary [&::-webkit-progress-bar]:bg-border [&::-webkit-progress-value]:rounded-full [&::-webkit-progress-value]:bg-primary"
      />
      <span className="text-sm font-semibold text-muted">
        {solved}/{total}
      </span>
    </header>
  );
}
