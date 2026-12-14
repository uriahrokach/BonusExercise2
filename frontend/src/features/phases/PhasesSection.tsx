import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";

import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { materialsQuery } from "../materials/materials";
import { CreateLessonsSheet } from "./CreateLessonsSheet";
import { OpenSwitch } from "./OpenSwitch";
import { getPhaseName, type Phase, phasesQuery, STATUS_LABELS } from "./phases";

export function PhasesSection({ courseId }: { courseId: string }) {
  const { data: phases, isError } = useQuery(phasesQuery(courseId));
  const unfinished = phases?.find((phase) => phase.status !== "published");

  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-lg font-bold">Phases</h2>
      {isError && <ErrorMessage>Couldn't load the phases.</ErrorMessage>}
      {phases && phases.length > 0 && (
        <ul className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
          {phases.map((phase) => (
            <li key={phase.id} className="flex items-center gap-3">
              <Link
                to="/courses/$courseId/phases/$phaseId"
                params={{ courseId, phaseId: phase.id }}
                className="flex min-h-14 flex-1 items-center justify-between gap-3 text-sm"
              >
                <span className="font-medium">{getPhaseName(phase, phases)}</span>
                {phase.status !== "published" && (
                  <span className="text-muted">{STATUS_LABELS[phase.status]}</span>
                )}
              </Link>
              {phase.status === "published" && <OpenSwitch courseId={courseId} phase={phase} />}
            </li>
          ))}
        </ul>
      )}
      {phases?.some((phase) => phase.status === "published") && (
        <p className="text-xs text-muted">
          Learners can play only open phases. New phases start locked.
        </p>
      )}
      {phases && unfinished && (
        <p className="text-sm text-muted">
          To create other lessons, let {getPhaseName(unfinished, phases)} finish, or open it to
          discard it.
        </p>
      )}
      {phases && !unfinished && <NewFiles courseId={courseId} phases={phases} />}
    </section>
  );
}

function NewFiles({ courseId, phases }: { courseId: string; phases: Phase[] }) {
  const { data: materials = [] } = useQuery(materialsQuery(courseId));
  const [isCreating, setIsCreating] = useState(false);
  const newFiles = materials.filter(
    (material) => material.status === "ready" && material.phase_number === null,
  );
  // New files for a week that already has lessons usually belong with them.
  const sameWeek = materials.find(
    (material) =>
      material.phase_number !== null && newFiles.some((file) => file.week === material.week),
  );

  if (materials.some((material) => material.status === "processing")) {
    return <p className="text-sm text-muted">Waiting for your files to be read…</p>;
  }
  if (newFiles.length === 0) {
    return (
      <p className="text-sm text-muted">
        {phases.length > 0
          ? "Add material above to create more lessons, or open a phase to change it."
          : "Add material above to create lessons."}
      </p>
    );
  }
  return (
    <>
      <Button onClick={() => setIsCreating(true)}>
        Create lessons from {newFiles.length} new {newFiles.length === 1 ? "file" : "files"}
      </Button>
      {isCreating && (
        <CreateLessonsSheet
          courseId={courseId}
          materials={materials}
          phases={phases}
          initialPhase={phases.find((phase) => phase.number === sameWeek?.phase_number)}
          onClose={() => setIsCreating(false)}
        />
      )}
    </>
  );
}
