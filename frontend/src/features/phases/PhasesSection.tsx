import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import type { FormEvent } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { materialsQuery } from "../materials/materials";
import { NoteField } from "./NoteField";
import { phasesQuery, STATUS_LABELS } from "./phases";

export function PhasesSection({ courseId }: { courseId: string }) {
  const { data: phases, isError } = useQuery(phasesQuery(courseId));

  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-lg font-bold">Phases</h2>
      {isError && <ErrorMessage>Couldn't load the phases.</ErrorMessage>}
      {phases && phases.length > 0 && (
        <ul className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
          {phases.map((phase) => (
            <li key={phase.id}>
              <Link
                to="/courses/$courseId/phases/$phaseId"
                params={{ courseId, phaseId: phase.id }}
                className="flex min-h-14 items-center justify-between gap-3 text-sm"
              >
                <span className="font-medium">Phase {phase.number}</span>
                <span className="text-muted">{STATUS_LABELS[phase.status]}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {phases?.every((phase) => phase.status === "published") && <StartPhase courseId={courseId} />}
    </section>
  );
}

function StartPhase({ courseId }: { courseId: string }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { data: materials = [] } = useQuery(materialsQuery(courseId));
  const newFiles = materials.filter((material) => material.status === "ready" && !material.phase_id);
  const isReading = materials.some((material) => material.status === "processing");
  const start = useMutation({
    mutationFn: (note: string) =>
      unwrap(
        api.POST("/api/v1/courses/{course_id}/phases", {
          params: { path: { course_id: courseId } },
          body: { note },
        }),
      ),
    onSuccess: async (phase) => {
      await queryClient.invalidateQueries(phasesQuery(courseId));
      await navigate({
        to: "/courses/$courseId/phases/$phaseId",
        params: { courseId, phaseId: phase.id },
      });
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    start.mutate(String(new FormData(event.currentTarget).get("note")));
  }

  if (isReading) return <p className="text-sm text-muted">Waiting for your files to be read…</p>;
  if (newFiles.length === 0) {
    return <p className="text-sm text-muted">Add material above to start a new phase.</p>;
  }
  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3">
      <NoteField />
      <p className="text-sm text-muted">
        The text of your files is sent to Anthropic, whose AI (Claude) writes the outline. Each use
        costs money.
      </p>
      {start.isError && <ErrorMessage>Couldn't start the phase. Try again.</ErrorMessage>}
      <Button type="submit" disabled={start.isPending}>
        Create outline from {newFiles.length} new {newFiles.length === 1 ? "file" : "files"}
      </Button>
    </form>
  );
}
