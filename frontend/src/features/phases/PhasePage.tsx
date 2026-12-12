import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { type Phase, phasesQuery, STATUS_LABELS, type Unit } from "./phases";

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
        {phase && (
          <>
            <h1 className="font-heading text-2xl font-bold">Phase {phase.number}</h1>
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
      {phase && <ProgressView progress={phase.progress} />}
      {phases && !phase && <p className="text-sm text-muted">This phase no longer exists.</p>}
      {phase?.units.map((unit, index) => <UnitView key={index} unit={unit} />)}
      {phase?.status === "failed" && <FailedPhaseActions courseId={courseId} phaseId={phase.id} />}
    </div>
  );
}

function ProgressView({ progress }: { progress: Phase["progress"] }) {
  const { lessons, lessons_ready, exercises_held_back, cost_usd } = progress;

  return (
    <div className="flex flex-col gap-1 text-sm text-muted empty:hidden">
      {lessons > 0 && (
        <p>
          {lessons_ready} of {lessons} lessons ready
        </p>
      )}
      {exercises_held_back > 0 && (
        <p>Exercises left out because they failed their checks: {exercises_held_back}</p>
      )}
      {cost_usd > 0 && <p>AI cost: ${cost_usd.toFixed(2)}</p>}
    </div>
  );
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

function FailedPhaseActions({ courseId, phaseId }: PhasePageProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const params = { path: { phase_id: phaseId } };
  const retry = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/phases/{phase_id}/retry", { params })),
    onSuccess: () => queryClient.invalidateQueries(phasesQuery(courseId)),
  });
  const discard = useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/v1/phases/{phase_id}", { params })),
    onSuccess: async () => {
      await navigate({ to: "/courses/$courseId/course", params: { courseId } });
      // Also refreshes the materials, which are free to use again.
      await queryClient.invalidateQueries({ queryKey: ["courses", courseId] });
    },
  });
  const isPending = retry.isPending || discard.isPending;

  function confirmAndDiscard() {
    if (window.confirm("Discard this phase and its lessons? Your files are kept.")) {
      discard.mutate();
    }
  }

  return (
    <div className="flex flex-col gap-3">
      {(retry.isError || discard.isError) && (
        <ErrorMessage>That didn't work. Try again.</ErrorMessage>
      )}
      <Button disabled={isPending} onClick={() => retry.mutate()}>
        Try again
      </Button>
      <button
        type="button"
        disabled={isPending}
        onClick={confirmAndDiscard}
        className="min-h-11 text-sm font-semibold text-primary"
      >
        Discard phase
      </button>
    </div>
  );
}
