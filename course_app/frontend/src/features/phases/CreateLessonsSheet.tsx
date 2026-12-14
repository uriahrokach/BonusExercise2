import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { type ReactNode, useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { Sheet } from "../../components/Sheet";
import { KIND_LABELS, type Material } from "../materials/materials";
import type { Phase } from "./phases";

interface CreateLessonsSheetProps {
  courseId: string;
  materials: Material[];
  /** The published phases, which the new lessons can replace. */
  phases: Phase[];
  /** The phase to suggest replacing. */
  initialPhase?: Phase;
  onClose: () => void;
}

export function CreateLessonsSheet({
  courseId,
  materials,
  phases,
  initialPhase,
  onClose,
}: CreateLessonsSheetProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [replaced, setReplaced] = useState(initialPhase);
  const [skippedIds, setSkippedIds] = useState<string[]>([]);
  const usable = materials.filter(
    ({ status, phase_number }) =>
      status === "ready" && (phase_number === null || phase_number === replaced?.number),
  );
  const chosenIds = usable.map((file) => file.id).filter((id) => !skippedIds.includes(id));
  const start = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/courses/{course_id}/phases", {
          params: { path: { course_id: courseId } },
          body: { material_ids: chosenIds, replaces: replaced?.id },
        }),
      ),
  });

  async function openPhase(phase: Phase) {
    await queryClient.invalidateQueries({ queryKey: ["courses", courseId] });
    await navigate({
      to: "/courses/$courseId/phases/$phaseId",
      params: { courseId, phaseId: phase.id },
    });
  }

  function toggleFile(id: string) {
    setSkippedIds(
      skippedIds.includes(id) ? skippedIds.filter((item) => item !== id) : [...skippedIds, id],
    );
  }

  return (
    <Sheet title="Create lessons" onClose={onClose}>
      {(close) => (
        <>
          {phases.length > 0 && (
            <fieldset className="flex flex-col gap-2">
              <legend className="mb-2 text-sm font-semibold">Where should they go?</legend>
              {phases.map((phase) => (
                <Choice
                  key={phase.id}
                  type="radio"
                  isChecked={replaced?.id === phase.id}
                  onChange={() => setReplaced(phase)}
                >
                  <span className="font-semibold">Replace phase {phase.number}</span>
                  <PhaseTitles phase={phase} />
                </Choice>
              ))}
              <Choice type="radio" isChecked={!replaced} onChange={() => setReplaced(undefined)}>
                <span className="font-semibold">Add a new phase</span>
                <span className="text-muted">Comes after the lessons you have now</span>
              </Choice>
            </fieldset>
          )}
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-sm font-semibold">Which files should they use?</legend>
            {usable.length === 0 && (
              <p className="text-sm text-muted">All your files are already used in a phase.</p>
            )}
            {usable.map((file) => (
              <Choice
                key={file.id}
                type="checkbox"
                isChecked={chosenIds.includes(file.id)}
                onChange={() => toggleFile(file.id)}
              >
                <span dir="auto" className="truncate font-semibold">
                  {file.filename}
                </span>
                <span className="text-muted">
                  {KIND_LABELS[file.kind]} · Week {file.week}
                  {file.phase_number === null && " · New"}
                </span>
              </Choice>
            ))}
          </fieldset>
          <p className="text-sm text-muted">
            {replaced &&
              `Phase ${replaced.number} stays until the new lessons are ready. Everyone keeps their XP, but starts the new lessons from the beginning. `}
            The text of these files is sent to Anthropic, whose AI (Claude) writes the lessons. This
            uses your Claude plan or API credit.
          </p>
          {start.isError && <ErrorMessage>Couldn't start. Try again.</ErrorMessage>}
          <Button
            disabled={chosenIds.length === 0 || start.isPending}
            onClick={() =>
              start.mutate(undefined, {
                onSuccess: async (phase) => {
                  await close();
                  await openPhase(phase);
                },
              })
            }
          >
            {replaced ? `Replace phase ${replaced.number}` : "Create lessons"}
          </Button>
        </>
      )}
    </Sheet>
  );
}

function PhaseTitles({ phase }: { phase: Phase }) {
  return (
    <span dir="auto" className="text-muted">
      {phase.units.map((unit) => unit.title).join(", ")}
    </span>
  );
}

interface ChoiceProps {
  type: "radio" | "checkbox";
  isChecked: boolean;
  onChange: () => void;
  children: ReactNode;
}

function Choice({ type, isChecked, onChange, children }: ChoiceProps) {
  return (
    <label
      className={`flex min-h-14 cursor-pointer items-center gap-3 rounded-xl border-2 px-3 py-2 text-sm transition-colors ${isChecked ? "border-ink bg-background" : "border-border"}`}
    >
      <input
        type={type}
        checked={isChecked}
        onChange={onChange}
        className="size-4.5 shrink-0 accent-primary"
      />
      <span className="flex min-w-0 flex-col">{children}</span>
    </label>
  );
}
