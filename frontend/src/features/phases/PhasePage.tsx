import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { OutlineEditor } from "./OutlineEditor";
import { type Outline, type Phase, phasesQuery, STATUS_LABELS } from "./phases";

interface PhasePageProps {
  courseId: string;
  phaseId: string;
}

export function PhasePage({ courseId, phaseId }: PhasePageProps) {
  const { data: phases, isError } = useQuery(phasesQuery(courseId));
  const [isEditing, setIsEditing] = useState(false);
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
      {phases && !phase && <p className="text-sm text-muted">This phase no longer exists.</p>}
      {phase?.outline && isEditing && (
        <OutlineEditor
          courseId={courseId}
          phaseId={phase.id}
          initialOutline={phase.outline}
          initialNote={phase.note}
          onClose={() => setIsEditing(false)}
        />
      )}
      {phase?.outline && !isEditing && <OutlineView outline={phase.outline} note={phase.note} />}
      {phase && !isEditing && (
        <PhaseActions courseId={courseId} phase={phase} onEdit={() => setIsEditing(true)} />
      )}
    </div>
  );
}

function OutlineView({ outline, note }: { outline: Outline; note: string }) {
  return (
    <>
      {/* Remove this once an AI model writes the outline. */}
      <p className="rounded-xl bg-social-soft p-4 text-sm text-social-text">
        This is a placeholder that only splits your files into equal parts. No AI has read them yet.
      </p>
      {outline.units.map((unit, unitIndex) => (
        <section
          key={unitIndex}
          className="flex flex-col gap-2 rounded-2xl border border-border bg-surface p-4"
        >
          <h2 dir="auto" className="font-semibold">
            {unit.title}
          </h2>
          <ol className="flex flex-col gap-1 text-sm">
            {unit.lessons.map((lesson, lessonIndex) => (
              <li key={lessonIndex} dir="auto">
                {lessonIndex + 1}. {lesson.goal}
              </li>
            ))}
          </ol>
        </section>
      ))}
      {note && (
        <p className="text-sm text-muted">
          Note for the AI: <bdi>{note}</bdi>
        </p>
      )}
    </>
  );
}

interface PhaseActionsProps {
  courseId: string;
  phase: Phase;
  onEdit: () => void;
}

function PhaseActions({ courseId, phase, onEdit }: PhaseActionsProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const params = { path: { phase_id: phase.id } };
  const approve = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/phases/{phase_id}/approve", { params })),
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
  const isPending = approve.isPending || discard.isPending;

  function confirmAndDiscard() {
    if (window.confirm("Discard this phase and its outline? Your files are kept.")) {
      discard.mutate();
    }
  }

  return (
    <div className="flex flex-col gap-3">
      {(approve.isError || discard.isError) && (
        <ErrorMessage>That didn't work. Try again.</ErrorMessage>
      )}
      {phase.status === "review" && (
        <div className="grid grid-cols-2 gap-3">
          <Button variant="secondary" disabled={isPending} onClick={onEdit}>
            Edit outline
          </Button>
          <Button disabled={isPending} onClick={() => approve.mutate()}>
            Approve
          </Button>
        </div>
      )}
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
