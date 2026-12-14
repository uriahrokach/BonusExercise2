import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ConfirmButton } from "../../components/ConfirmButton";
import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { ProgressBar } from "../../components/ProgressBar";
import { materialsQuery } from "../materials/materials";
import { CreateLessonsSheet } from "./CreateLessonsSheet";
import { FeedbackSheet } from "./FeedbackSheet";
import { getPhaseName, type Phase, phasesQuery, STATUS_LABELS, type Unit } from "./phases";

interface PhasePageProps {
  courseId: string;
  phaseId: string;
}

export function PhasePage({ courseId, phaseId }: PhasePageProps) {
  const { data: phases, isError } = useQuery(phasesQuery(courseId));
  const phase = phases?.find((item) => item.id === phaseId);

  return (
    <div className="flex flex-col gap-5">
      <div>
        <Link
          to="/courses/$courseId/course"
          params={{ courseId }}
          className="inline-flex min-h-11 items-center text-sm font-semibold text-primary"
        >
          Back to course
        </Link>
        {phases && phase && (
          <>
            <h1 className="font-heading text-2xl font-bold">{getPhaseName(phase, phases)}</h1>
            <p role="status" className="text-sm text-muted">
              {STATUS_LABELS[phase.status]}
            </p>
          </>
        )}
      </div>
      {isError && <ErrorMessage>Couldn't load the phase.</ErrorMessage>}
      {phase?.error && <ErrorMessage>{phase.error}</ErrorMessage>}
      {phase?.status === "building" && (
        <p className="text-sm text-muted">
          Each lesson takes a minute or two. You can leave this page and come back.
        </p>
      )}
      {phase?.feedback && <FeedbackView phase={phase} />}
      {phase && <ProgressView progress={phase.progress} />}
      {phases && !phase && <p className="text-sm text-muted">This phase no longer exists.</p>}
      {phase?.units.map((unit, index) => <UnitView key={index} unit={unit} />)}
      {phases && phase && <PhaseActions courseId={courseId} phase={phase} phases={phases} />}
    </div>
  );
}

function FeedbackView({ phase }: { phase: Phase }) {
  return (
    <div className="flex flex-col gap-2 rounded-2xl bg-background p-4 text-sm">
      <p className="font-semibold">Your feedback</p>
      <p dir="auto" className="whitespace-pre-line">
        {phase.feedback}
      </p>
      {phase.changes && (
        <>
          <p className="font-semibold">What Claude changed</p>
          <p dir="auto" className="whitespace-pre-line">
            {phase.changes}
          </p>
        </>
      )}
    </div>
  );
}

function ProgressView({ progress }: { progress: Phase["progress"] }) {
  const { lessons, lessons_ready, exercises_held_back, cost_usd, tokens } = progress;

  return (
    <div className="flex flex-col gap-1 text-sm text-muted empty:hidden">
      {lessons > 0 && (
        <p>
          {lessons_ready} of {lessons} lessons ready
        </p>
      )}
      {lessons_ready < lessons && (
        <div className="flex">
          <ProgressBar label="Lessons ready" value={lessons_ready} max={lessons} />
        </div>
      )}
      {exercises_held_back > 0 && (
        <p>Exercises left out because they failed their checks: {exercises_held_back}</p>
      )}
      {cost_usd > 0 && <p>AI cost: ${cost_usd.toFixed(2)}</p>}
      {tokens.length > 0 && <TokensView tokens={tokens} />}
    </div>
  );
}

const STEP_NAMES = {
  planner: "Planner",
  reshaper: "Planner, with your feedback",
  writer: "Writer",
  reviewer: "Reviewer",
  rewrite: "Writer, fixing",
};

function TokensView({ tokens }: { tokens: Phase["progress"]["tokens"] }) {
  return (
    <details>
      <summary className="cursor-pointer">
        Tokens: {formatTokens(sumOf(tokens, "input_tokens"))} read,{" "}
        {formatTokens(sumOf(tokens, "output_tokens"))} written
      </summary>
      <table className="mt-2 w-full text-start tabular-nums">
        <thead>
          <tr className="text-xs">
            <th className="text-start font-semibold">Step</th>
            <th className="text-end font-semibold">Calls</th>
            <th className="text-end font-semibold">Read</th>
            <th className="text-end font-semibold">From cache</th>
            <th className="text-end font-semibold">Written</th>
          </tr>
        </thead>
        <tbody>
          {tokens.map((step) => (
            <tr key={step.step}>
              <td>{STEP_NAMES[step.step]}</td>
              <td className="text-end">{step.calls}</td>
              <td className="text-end">{formatTokens(step.input_tokens)}</td>
              <td className="text-end">{formatTokens(step.cache_read_tokens)}</td>
              <td className="text-end">{formatTokens(step.output_tokens)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1 text-xs">Written includes Claude's thinking.</p>
    </details>
  );
}

function sumOf(
  tokens: Phase["progress"]["tokens"],
  key: "input_tokens" | "output_tokens",
): number {
  return tokens.reduce((total, step) => total + step[key], 0);
}

function formatTokens(count: number): string {
  return count < 1000 ? String(count) : `${(count / 1000).toFixed(1)}k`;
}

function UnitView({ unit }: { unit: Unit }) {
  return (
    <section className="flex flex-col gap-2 rounded-2xl border border-border bg-surface p-4">
      <h2 dir="auto" className="font-semibold">
        {unit.title}
      </h2>
      <ol className="flex flex-col gap-1 text-sm">
        {unit.lessons.map((lesson, index) => (
          <li key={index} dir="auto">
            {index + 1}. {lesson.goal}
            {lesson.status === "ready" && <span className="text-correct"> ✓</span>}
          </li>
        ))}
      </ol>
    </section>
  );
}

interface PhaseActionsProps {
  courseId: string;
  phase: Phase;
  phases: Phase[];
}

function PhaseActions({ courseId, phase, phases }: PhaseActionsProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const params = { path: { phase_id: phase.id } };
  const retry = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/phases/{phase_id}/retry", { params })),
    onSuccess: () => queryClient.invalidateQueries(phasesQuery(courseId)),
  });
  const discard = useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/v1/phases/{phase_id}", { params })),
    onSuccess: async () => {
      await navigate({ to: "/courses/$courseId/course", params: { courseId } });
      // Also refreshes the course map, and the files, which are free to use again.
      await queryClient.invalidateQueries({ queryKey: ["courses", courseId] });
    },
  });
  const isPending = retry.isPending || discard.isPending;
  const isPublished = phase.status === "published";

  return (
    <div className="flex flex-col gap-3">
      {retry.isError && <ErrorMessage>That didn't work. Try again.</ErrorMessage>}
      {discard.isError && (
        <ErrorMessage>
          Couldn't discard it. If the AI is planning the lessons, try again in a minute.
        </ErrorMessage>
      )}
      {phase.status === "failed" && (
        <Button disabled={isPending} onClick={() => retry.mutate()}>
          Try again
        </Button>
      )}
      {isPublished && <ChangePhase courseId={courseId} phase={phase} phases={phases} />}
      <ConfirmButton
        title={isPublished ? `Remove phase ${phase.number}?` : "Discard these lessons?"}
        text={
          isPublished
            ? "Its lessons disappear for everyone in the course. Everyone keeps their XP, and your files are kept."
            : "The AI stops after the lesson it is writing now. Your files and published lessons are kept."
        }
        confirmLabel={isPublished ? "Remove" : "Discard"}
        disabled={isPending}
        onConfirm={() => discard.mutate()}
      >
        {isPublished ? "Remove from the course" : "Discard"}
      </ConfirmButton>
    </div>
  );
}

function ChangePhase({ courseId, phase, phases }: PhaseActionsProps) {
  const { data: materials } = useQuery(materialsQuery(courseId));
  // The text the feedback sheet starts with, while it is open.
  const [feedbackDraft, setFeedbackDraft] = useState<string | null>(null);
  const [isReplacing, setIsReplacing] = useState(false);

  // Only one phase can be built at a time.
  if (phases.some((other) => other.status !== "published")) return null;
  return (
    <>
      {phase.claims.length > 0 && (
        <ClaimsView claims={phase.claims} onAsk={() => setFeedbackDraft(describeClaims(phase))} />
      )}
      <Button onClick={() => setFeedbackDraft("")}>Tell Claude what to change</Button>
      {feedbackDraft !== null && (
        <FeedbackSheet
          courseId={courseId}
          phase={phase}
          initialFeedback={feedbackDraft}
          onClose={() => setFeedbackDraft(null)}
        />
      )}
      <Button variant="secondary" disabled={!materials} onClick={() => setIsReplacing(true)}>
        Replace with other files
      </Button>
      {materials && isReplacing && (
        <CreateLessonsSheet
          courseId={courseId}
          materials={materials}
          phases={phases}
          initialPhase={phase}
          onClose={() => setIsReplacing(false)}
        />
      )}
    </>
  );
}

function ClaimsView({ claims, onAsk }: { claims: Phase["claims"]; onAsk: () => void }) {
  return (
    <section className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4">
      <h2 className="font-semibold">Answers learners say were right</h2>
      <ul className="flex flex-col gap-3 text-sm">
        {claims.map((claim, index) => (
          <li key={index} className="flex flex-col gap-0.5">
            <span dir="auto" className="text-muted">
              {claim.lesson_goal}
            </span>
            <span dir="auto">
              <MathText>{claim.question}</MathText>
            </span>
            <span>
              Answered: <bdi className="font-semibold">{claim.response}</bdi>
              {" · "}Accepted:{" "}
              {claim.accepted.map((text, textIndex) => (
                // Each on its own, since Hebrew and English answers would mix.
                <span key={textIndex}>
                  {textIndex > 0 && ", "}
                  <bdi>{text}</bdi>
                </span>
              ))}
            </span>
          </li>
        ))}
      </ul>
      <Button variant="secondary" onClick={onAsk}>
        Ask Claude to fix these
      </Button>
    </section>
  );
}

function describeClaims(phase: Phase): string {
  const lines = phase.claims.map(
    (claim) => `- ${claim.lesson_goal}: "${claim.question}", answered "${claim.response}"`,
  );
  return [
    "Learners say these typed answers were right. Accept each one that is right, and keep everything else as it is.",
    ...lines,
  ].join("\n");
}
