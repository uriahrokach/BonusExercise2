import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ConfirmSheet } from "../../components/ConfirmSheet";
import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { ProgressBar } from "../../components/ProgressBar";
import { RichText } from "../../components/RichText";
import { Exercise, TYPE_LABELS } from "../../exercises";
import type { ExerciseResponse } from "../../exercises/types";
import { moveToNextQuestion } from "../../transitions";
import { useCurrentCourse } from "../courses/queries";
import { reviewQuery } from "../review/queries";
import { ReviewResult } from "../review/ReviewResult";
import { AnswerFeedback } from "./AnswerFeedback";
import { LessonResult } from "./LessonResult";
import { type AnswerResult, pathQuery, type Run, statsQuery } from "./queries";

export function LessonFailedPage({ courseId, isReview = false }: { courseId: string; isReview?: boolean }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-3 p-5">
      <ErrorMessage>{`Couldn't open this ${isReview ? "review" : "lesson"}.`}</ErrorMessage>
      <Link
        to="/courses/$courseId"
        params={{ courseId }}
        className="inline-flex min-h-11 items-center text-sm font-semibold text-primary"
      >
        Back to the course
      </Link>
    </main>
  );
}

export function LessonPage({ courseId, run }: { courseId: string; run: Run }) {
  return (
    <div className="mx-auto flex h-dvh max-w-md flex-col overflow-hidden bg-surface md:max-w-2xl">
      <LessonPlayer courseId={courseId} run={run} />
    </div>
  );
}

function LessonPlayer({ courseId, run }: { courseId: string; run: Run }) {
  const queryClient = useQueryClient();
  const isHebrew = useCurrentCourse()?.language === "he";
  // A review mixes lessons, so it has no concept card.
  const [hasReadCard, setHasReadCard] = useState(run.is_review);
  // The exercises still to solve. A wrong one goes back to the end.
  const [queue, setQueue] = useState(run.exercises);
  const [turn, setTurn] = useState(0);
  const [response, setResponse] = useState<ExerciseResponse | null>(null);
  const [result, setResult] = useState<AnswerResult | null>(null);
  const [isClaimed, setIsClaimed] = useState(false);
  const params = { path: { run_id: run.id } };
  const answer = useMutation({
    mutationFn: (body: { exercise_id: string; response: ExerciseResponse }) =>
      unwrap(api.POST("/api/v1/runs/{run_id}/answers", { params, body })),
    onSuccess: setResult,
  });
  const claim = useMutation({
    mutationFn: (attemptId: string) =>
      unwrap(
        api.POST("/api/v1/runs/{run_id}/answers/{attempt_id}/claim", {
          params: { path: { run_id: run.id, attempt_id: attemptId } },
        }),
      ),
    onSuccess: () => setIsClaimed(true),
  });
  const finish = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/runs/{run_id}/finish", { params })),
    onSuccess: () =>
      Promise.all([
        // Also while the map is closed, so that it opens with the next lesson unlocked.
        queryClient.invalidateQueries({ ...pathQuery(courseId), refetchType: "all" }),
        queryClient.invalidateQueries({ ...reviewQuery(courseId), refetchType: "all" }),
        queryClient.invalidateQueries(statsQuery),
      ]),
  });
  const [current, ...rest] = queue;

  function goOn() {
    if (!current || !result) return;
    const next = result.is_correct || isClaimed ? rest : [...rest, current];
    moveToNextQuestion(() => {
      setQueue(next);
      setTurn(turn + 1);
      setResponse(null);
      setResult(null);
      setIsClaimed(false);
    });
    if (next.length === 0) finish.mutate();
  }

  if (finish.data && run.is_review) return <ReviewResult courseId={courseId} result={finish.data} />;
  if (finish.data) return <LessonResult courseId={courseId} result={finish.data} />;
  return (
    <>
      <LessonHeader
        courseId={courseId}
        solved={run.exercises.length - queue.length}
        total={run.exercises.length}
        isStarted={turn > 0}
        isReview={run.is_review}
      />
      <main
        dir={isHebrew ? "rtl" : "ltr"}
        className="flex flex-1 flex-col gap-4 overflow-x-hidden overflow-y-auto px-5 pt-2 pb-5"
      >
        {!hasReadCard && <ConceptCard run={run} />}
        {hasReadCard && current && (
          // A new turn starts without the previous answer.
          <div key={turn} className="question flex flex-col gap-4">
            {run.is_review && <ReviewLabels exercise={current} />}
            <p dir="ltr" className="text-xs font-bold tracking-wide text-social uppercase">
              {TYPE_LABELS[current.content.type]}
            </p>
            <Exercise
              content={current.content}
              onChange={setResponse}
              solution={result?.correct_response ?? null}
            />
          </div>
        )}
      </main>
      {/* The explanation slides over the button, which stays where it is. */}
      <div className="grid *:[grid-area:1/1]">
        <footer inert={result !== null} className="flex flex-col gap-3 self-end border-t border-border p-5">
          {(answer.isError || finish.isError) && (
            <ErrorMessage>That didn't work. Try again.</ErrorMessage>
          )}
          {!hasReadCard && (
            <Button onClick={() => moveToNextQuestion(() => setHasReadCard(true))}>
              Start
            </Button>
          )}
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
        {result && (
          <AnswerFeedback
            result={result}
            isHebrew={isHebrew}
            isClaimed={isClaimed}
            claimFailed={claim.isError}
            onClaim={claim.isPending ? undefined : () => claim.mutate(result.attempt_id)}
            onContinue={goOn}
          />
        )}
      </div>
    </>
  );
}

/** Which lesson a review exercise is from, and why it came back. */
function ReviewLabels({ exercise }: { exercise: Run["exercises"][number] }) {
  return (
    <div className="flex flex-col items-start gap-1.5 text-xs font-semibold">
      <span className="rounded-full bg-social-soft px-2.5 py-1 text-social-text">
        Review · <MathText>{exercise.lesson_goal ?? ""}</MathText>
      </span>
      {exercise.missed_before && (
        <span dir="ltr" className="rounded-full bg-primary-soft px-2.5 py-1 text-primary">
          You missed this one before
        </span>
      )}
    </div>
  );
}

function ConceptCard({ run }: { run: Run }) {
  return (
    <div className="question flex flex-col gap-4">
      <h1 className="font-heading text-xl leading-snug font-bold">
        <MathText>{run.goal}</MathText>
      </h1>
      <div className="rounded-2xl bg-background p-4 leading-relaxed">
        <RichText>{run.concept_card}</RichText>
      </div>
    </div>
  );
}

interface LessonHeaderProps {
  courseId: string;
  solved: number;
  total: number;
  isStarted: boolean;
  isReview: boolean;
}

function LessonHeader({ courseId, solved, total, isStarted, isReview }: LessonHeaderProps) {
  const navigate = useNavigate();

  const [isAsking, setIsAsking] = useState(false);
  const leave = () =>
    navigate({ to: isReview ? "/courses/$courseId/review" : "/courses/$courseId", params: { courseId } });
  const kind = isReview ? "review" : "lesson";

  return (
    <header className="flex items-center gap-3 px-5 py-3">
      <button
        type="button"
        aria-label={`Close ${kind}`}
        onClick={() => (isStarted ? setIsAsking(true) : leave())}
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
      <ProgressBar label={isReview ? "Review progress" : "Lesson progress"} value={solved} max={total} />
      <span className="text-sm font-semibold text-muted">
        {solved}/{total}
      </span>
      {isAsking && (
        <ConfirmSheet
          title={`Leave this ${kind}?`}
          text={isReview ? "What you answered still counts." : "You'll start it from the beginning next time."}
          confirmLabel="Leave"
          onConfirm={leave}
          onClose={() => setIsAsking(false)}
        />
      )}
    </header>
  );
}
