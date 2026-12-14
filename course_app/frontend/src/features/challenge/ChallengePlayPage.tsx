import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ConfirmSheet } from "../../components/ConfirmSheet";
import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { RichText } from "../../components/RichText";
import { Exercise, TYPE_LABELS } from "../../exercises";
import type { ExerciseContent, ExerciseResponse } from "../../exercises/types";
import { useCurrentCourse } from "../courses/queries";
import { statsQuery } from "../learning/queries";
import { challengeQuery, type EntryResult, type Sheet, type SheetProblem } from "./queries";

export function ChallengeFailedPage({ courseId }: { courseId: string }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-3 p-5">
      <ErrorMessage>Couldn't open the challenge. It may be closed or already taken.</ErrorMessage>
      <Link
        to="/courses/$courseId/challenge"
        params={{ courseId }}
        className="inline-flex min-h-11 items-center text-sm font-semibold text-primary"
      >
        Back to the challenge
      </Link>
    </main>
  );
}

export function ChallengePlayPage({ courseId, sheet }: { courseId: string; sheet: Sheet }) {
  const queryClient = useQueryClient();
  const isHebrew = useCurrentCourse()?.language === "he";
  const [problems, setProblems] = useState(sheet.problems);
  const [current, setCurrent] = useState(() => Math.max(0, problems.findIndex(isOpen)));
  const [response, setResponse] = useState<ExerciseResponse | null>(null);
  const path = { params: { path: { challenge_id: sheet.challenge_id } } };

  function update(number: number, problem: SheetProblem) {
    setProblems(problems.map((item, index) => (index === number ? problem : item)));
    setResponse(null);
  }

  const answer = useMutation({
    mutationFn: (body: { problem: number; response: ExerciseResponse }) =>
      unwrap(api.POST("/api/v1/challenges/{challenge_id}/answers", { ...path, body })),
    onSuccess: (result, body) => update(body.problem, result.problem),
  });
  const hint = useMutation({
    mutationFn: (problem: number) =>
      unwrap(api.POST("/api/v1/challenges/{challenge_id}/hints", { ...path, body: { problem } })),
    onSuccess: (result, problem) => update(problem, result),
  });
  const finish = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/challenges/{challenge_id}/finish", path)),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ ...challengeQuery(courseId), refetchType: "all" }),
        queryClient.invalidateQueries(statsQuery),
      ]),
  });
  const secondsLeft = useSecondsLeft(sheet.deadline);
  const isTimeUp = secondsLeft === 0;
  useEffect(() => {
    if (isTimeUp && finish.isIdle) finish.mutate();
  }, [isTimeUp, finish]);

  if (finish.data) return <Result courseId={courseId} result={finish.data} />;

  const problem = problems[current];
  if (!problem) return null;
  const step = problem.steps.at(-1);
  const openStep = step && step.is_correct === null ? step : null;
  const nextOpen = problems.findIndex((item, index) => index > current && isOpen(item));
  const firstOpen = problems.findIndex(isOpen);
  const goTo = (number: number) => {
    setCurrent(number);
    setResponse(null);
  };

  return (
    <div className="mx-auto flex h-dvh max-w-md flex-col overflow-hidden bg-surface md:max-w-2xl">
      <Header courseId={courseId} secondsLeft={secondsLeft} />
      <nav aria-label="Problems" className="flex gap-2 px-5 pb-2">
        {problems.map((item, index) => (
          <button
            key={index}
            type="button"
            aria-label={`Problem ${index + 1}`}
            aria-current={index === current ? "step" : undefined}
            onClick={() => goTo(index)}
            className={`flex size-9 items-center justify-center rounded-full text-sm font-bold aria-[current]:ring-2 aria-[current]:ring-ink ${isOpen(item) ? "bg-background text-muted" : "bg-correct-soft text-correct-text"}`}
          >
            {index + 1}
          </button>
        ))}
      </nav>
      <main
        dir={isHebrew ? "rtl" : "ltr"}
        className="flex flex-1 flex-col gap-4 overflow-x-hidden overflow-y-auto px-5 pt-2 pb-5"
      >
        <div className="flex flex-col gap-2">
          <h1 className="font-heading text-xl leading-snug font-bold">
            <MathText>{problem.title}</MathText>
          </h1>
          <div className="rounded-2xl bg-background p-4 leading-relaxed">
            <RichText>{problem.setup}</RichText>
          </div>
        </div>
        {problem.steps.map((item, index) =>
          item.is_correct === null ? (
            <div key={`${current}-${index}`} className="flex animate-enter flex-col gap-3">
              <p dir="ltr" className="text-xs font-bold tracking-wide text-social uppercase">
                Step {index + 1} of {problem.step_count} · {TYPE_LABELS[item.content.type]}
              </p>
              {item.hint && (
                <p className="rounded-xl bg-social-soft p-3 text-sm text-social-text">
                  <MathText>{item.hint}</MathText>
                </p>
              )}
              <Exercise content={item.content} onChange={setResponse} solution={null} />
            </div>
          ) : (
            <AnsweredStep key={index} number={index} content={item.content} isCorrect={item.is_correct} />
          ),
        )}
      </main>
      <footer className="flex flex-col gap-3 border-t border-border p-5">
        {(answer.isError || hint.isError || finish.isError) && (
          <ErrorMessage>That didn't work. Try again.</ErrorMessage>
        )}
        {openStep ? (
          <div className="grid grid-cols-[auto_1fr] gap-3">
            <Button
              variant="secondary"
              disabled={openStep.hint !== null || hint.isPending}
              onClick={() => hint.mutate(current)}
            >
              Hint (−5)
            </Button>
            <Button
              disabled={!response || answer.isPending}
              onClick={() => response && answer.mutate({ problem: current, response })}
            >
              Check
            </Button>
          </div>
        ) : firstOpen === -1 ? (
          <Button disabled={finish.isPending} onClick={() => finish.mutate()}>
            Finish
          </Button>
        ) : (
          <Button onClick={() => goTo(nextOpen === -1 ? firstOpen : nextOpen)}>Next problem</Button>
        )}
        {openStep && firstOpen !== -1 && (
          <button
            type="button"
            onClick={() => goTo(nextOpen === -1 ? firstOpen : nextOpen)}
            disabled={nextOpen === -1 && firstOpen === current}
            className="min-h-11 text-sm font-semibold text-muted disabled:hidden"
          >
            Skip for now
          </button>
        )}
      </footer>
    </div>
  );
}

function isOpen(problem: SheetProblem): boolean {
  return problem.steps.length < problem.step_count || problem.steps.at(-1)?.is_correct === null;
}

function AnsweredStep({
  number,
  content,
  isCorrect,
}: {
  number: number;
  content: ExerciseContent;
  isCorrect: boolean;
}) {
  return (
    <div className="flex flex-col gap-1 rounded-2xl border border-border p-3 text-sm">
      <p dir="ltr" className="flex justify-between text-xs font-bold tracking-wide uppercase">
        <span className="text-muted">Step {number + 1}</span>
        <span className={isCorrect ? "text-correct" : "text-primary"}>
          {isCorrect ? "Right" : "Not right"}
        </span>
      </p>
      <MathText>{describeStep(content)}</MathText>
    </div>
  );
}

function describeStep(content: ExerciseContent): string {
  switch (content.type) {
    case "multiple_choice":
      return content.question;
    case "true_false":
      return content.statement;
    case "fill_blank":
      return content.text;
    default:
      return content.instruction;
  }
}

function Header({ courseId, secondsLeft }: { courseId: string; secondsLeft: number }) {
  const navigate = useNavigate();
  const [isAsking, setIsAsking] = useState(false);
  const minutes = Math.floor(secondsLeft / 60);
  const seconds = String(secondsLeft % 60).padStart(2, "0");

  return (
    <header className="flex items-center gap-3 px-5 py-3">
      <button
        type="button"
        aria-label="Close challenge"
        onClick={() => setIsAsking(true)}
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
      <span className="flex-1 font-heading font-bold">Weekly challenge</span>
      <span
        role="timer"
        aria-label="Time left"
        className={`font-heading text-lg font-bold tabular-nums ${secondsLeft < 300 ? "text-primary" : ""}`}
      >
        {minutes}:{seconds}
      </span>
      {isAsking && (
        <ConfirmSheet
          title="Leave the challenge?"
          text="The clock keeps running. Come back before it ends to answer the rest."
          confirmLabel="Leave"
          onConfirm={() => navigate({ to: "/courses/$courseId/challenge", params: { courseId } })}
          onClose={() => setIsAsking(false)}
        />
      )}
    </header>
  );
}

function useSecondsLeft(deadline: string): number {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return Math.max(0, Math.floor((Date.parse(deadline) - now) / 1000));
}

function Result({ courseId, result }: { courseId: string; result: EntryResult }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center gap-4 p-5 text-center">
      <p className="text-xs font-bold tracking-wide text-primary uppercase">Challenge done</p>
      <p className="animate-pop font-heading text-6xl font-bold">{result.score}</p>
      <p className="text-muted">out of 100 · +{result.xp} XP</p>
      <p className="text-sm text-muted">Worked solutions open when the challenge closes.</p>
      <Link
        to="/courses/$courseId/challenge"
        params={{ courseId }}
        className="flex min-h-11 w-full items-center justify-center rounded-xl bg-primary px-4 text-sm font-semibold text-surface"
      >
        See how others did
      </Link>
    </main>
  );
}
