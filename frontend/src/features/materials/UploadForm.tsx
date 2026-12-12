import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ChangeEvent, useState } from "react";

import { ErrorMessage } from "../../components/ErrorMessage";
import { FIELD_STYLE } from "../../components/fieldStyle";
import {
  ACCEPTED_FILES,
  KIND_LABELS,
  MAX_FILE_BYTES,
  type MaterialKind,
  materialsQuery,
  uploadMaterial,
} from "./materials";

const WEEKS = Array.from({ length: 30 }, (_, index) => index + 1);

export function UploadForm({ courseId }: { courseId: string }) {
  const queryClient = useQueryClient();
  const [kind, setKind] = useState<MaterialKind>("lecture");
  const [week, setWeek] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const upload = useMutation({
    mutationFn: async (files: File[]) => {
      for (const file of files) await uploadMaterial(courseId, file, kind, week);
    },
    onError: () => setError("Uploading stopped before it finished. Check the list and try again."),
    onSettled: () => queryClient.invalidateQueries(materialsQuery(courseId)),
  });

  function handleFiles(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    // Lets the same file be chosen again, for example after an error.
    event.target.value = "";
    const unusable = files.find((file) => file.size === 0 || file.size > MAX_FILE_BYTES);
    if (unusable) {
      setError(`${unusable.name} is empty or larger than 50 MB.`);
      return;
    }
    setError(null);
    upload.mutate(files);
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-2 gap-3">
        <label className="flex flex-col gap-1.5 text-sm font-semibold">
          Type
          <select
            value={kind}
            onChange={(event) => setKind(event.target.value as MaterialKind)}
            className={FIELD_STYLE}
          >
            {Object.entries(KIND_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-sm font-semibold">
          Week
          <select
            value={week}
            onChange={(event) => setWeek(Number(event.target.value))}
            className={FIELD_STYLE}
          >
            {WEEKS.map((number) => (
              <option key={number}>{number}</option>
            ))}
          </select>
        </label>
      </div>
      {error && <ErrorMessage>{error}</ErrorMessage>}
      <label
        className={`flex min-h-11 cursor-pointer items-center justify-center rounded-xl bg-primary px-4 text-sm font-semibold text-surface focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-primary ${upload.isPending ? "opacity-60" : ""}`}
      >
        {upload.isPending ? "Uploading…" : "Add files"}
        <input
          type="file"
          multiple
          accept={ACCEPTED_FILES}
          disabled={upload.isPending}
          onChange={handleFiles}
          className="sr-only"
        />
      </label>
      <p className="text-sm text-muted">PDF, Word, PowerPoint, Markdown or text, up to 50 MB.</p>
    </div>
  );
}
