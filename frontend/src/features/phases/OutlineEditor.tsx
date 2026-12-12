import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { FIELD_STYLE } from "../../components/fieldStyle";
import { NoteField } from "./NoteField";
import { mergeLessons, mergeUnits, mergeUp, moveUp, removeAt, replaceAt } from "./outlineEdits";
import { type Outline, phasesQuery, type UnitPlan } from "./phases";

interface OutlineEditorProps {
  courseId: string;
  phaseId: string;
  initialOutline: Outline;
  initialNote: string;
  onClose: () => void;
}

export function OutlineEditor(props: OutlineEditorProps) {
  const { courseId, phaseId, initialOutline, initialNote, onClose } = props;
  const queryClient = useQueryClient();
  const [units, setUnits] = useState(initialOutline.units);
  const save = useMutation({
    mutationFn: (note: string) =>
      unwrap(
        api.PUT("/api/v1/phases/{phase_id}/outline", {
          params: { path: { phase_id: phaseId } },
          body: { note, outline: { units } },
        }),
      ),
    onSuccess: async () => {
      await queryClient.invalidateQueries(phasesQuery(courseId));
      onClose();
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    save.mutate(String(new FormData(event.currentTarget).get("note")));
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-5">
      {units.map((unit, index) => (
        <fieldset
          key={index}
          className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4"
        >
          <NameInput
            label={`Unit ${index + 1}`}
            value={unit.title}
            onChange={(title) => setUnits(replaceAt(units, index, { ...unit, title }))}
          />
          <RowActions
            name={`unit ${index + 1}`}
            isFirst={index === 0}
            isOnly={units.length === 1}
            onMoveUp={() => setUnits(moveUp(units, index))}
            onMergeUp={() => setUnits(mergeUp(units, index, mergeUnits))}
            onRemove={() => setUnits(removeAt(units, index))}
          />
          <LessonsEditor
            unit={unit}
            unitNumber={index + 1}
            onChange={(lessons) => setUnits(replaceAt(units, index, { ...unit, lessons }))}
          />
        </fieldset>
      ))}
      <NoteField initial={initialNote} />
      {save.isError && <ErrorMessage>Couldn't save the outline. Try again.</ErrorMessage>}
      <div className="grid grid-cols-2 gap-3">
        <Button variant="secondary" disabled={save.isPending} onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" disabled={save.isPending}>
          Save
        </Button>
      </div>
    </form>
  );
}

interface LessonsEditorProps {
  unit: UnitPlan;
  unitNumber: number;
  onChange: (lessons: UnitPlan["lessons"]) => void;
}

function LessonsEditor({ unit, unitNumber, onChange }: LessonsEditorProps) {
  const { lessons } = unit;

  return (
    <ol className="flex flex-col gap-3 border-s-2 border-border ps-3">
      {lessons.map((lesson, index) => (
        <li key={index} className="flex flex-col">
          <NameInput
            label={`Lesson ${index + 1}`}
            value={lesson.goal}
            onChange={(goal) => onChange(replaceAt(lessons, index, { ...lesson, goal }))}
          />
          <RowActions
            name={`unit ${unitNumber} lesson ${index + 1}`}
            isFirst={index === 0}
            isOnly={lessons.length === 1}
            onMoveUp={() => onChange(moveUp(lessons, index))}
            onMergeUp={() => onChange(mergeUp(lessons, index, mergeLessons))}
            onRemove={() => onChange(removeAt(lessons, index))}
          />
        </li>
      ))}
    </ol>
  );
}

interface NameInputProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
}

function NameInput({ label, value, onChange }: NameInputProps) {
  return (
    <label className="flex flex-col gap-1.5 text-sm font-semibold">
      {label}
      <input
        required
        // Rejects names made only of spaces, as the server does.
        pattern=".*\S.*"
        maxLength={200}
        dir="auto"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={FIELD_STYLE}
      />
    </label>
  );
}

interface RowActionsProps {
  // Tells screen reader users which row a button belongs to.
  name: string;
  isFirst: boolean;
  isOnly: boolean;
  onMoveUp: () => void;
  onMergeUp: () => void;
  onRemove: () => void;
}

function RowActions({ name, isFirst, isOnly, onMoveUp, onMergeUp, onRemove }: RowActionsProps) {
  const actions = [
    { label: "Move up", onClick: onMoveUp, disabled: isFirst },
    { label: "Merge with above", onClick: onMergeUp, disabled: isFirst },
    // An outline needs at least one unit, and a unit at least one lesson.
    { label: "Remove", onClick: onRemove, disabled: isOnly },
  ];

  return (
    <div className="flex gap-4">
      {actions.map((action) => (
        <button
          key={action.label}
          type="button"
          aria-label={`${action.label}: ${name}`}
          disabled={action.disabled}
          onClick={action.onClick}
          className="min-h-11 text-sm font-semibold text-primary disabled:text-muted disabled:opacity-50"
        >
          {action.label}
        </button>
      ))}
    </div>
  );
}
