import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import { ConfirmButton } from "../../components/ConfirmButton";
import { ErrorMessage } from "../../components/ErrorMessage";
import { KIND_LABELS, type Material, materialsQuery } from "./materials";
import { UploadForm } from "./UploadForm";

export function MaterialsSection({ courseId }: { courseId: string }) {
  const { data: materials = [], isError } = useQuery(materialsQuery(courseId));

  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-lg font-bold">Material</h2>
      {isError && <ErrorMessage>Couldn't load the material.</ErrorMessage>}
      {materials.length > 0 && (
        <ul className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
          {materials.map((material) => (
            <MaterialRow key={material.id} courseId={courseId} material={material} />
          ))}
        </ul>
      )}
      <UploadForm courseId={courseId} />
    </section>
  );
}

function MaterialRow({ courseId, material }: { courseId: string; material: Material }) {
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () =>
      unwrap(
        api.DELETE("/api/v1/materials/{material_id}", {
          params: { path: { material_id: material.id } },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries(materialsQuery(courseId)),
  });

  return (
    <li className="py-3 text-sm">
      <div className="flex items-center gap-3">
        <div className="min-w-0 flex-1">
          <p dir="auto" className="truncate font-medium">
            {material.filename}
          </p>
          <p className="text-muted">
            {KIND_LABELS[material.kind]} · Week {material.week} · <Status material={material} />
          </p>
        </div>
        {material.phase_number === null ? (
          <ConfirmButton
            title="Remove this file?"
            text={material.filename}
            confirmLabel="Remove"
            aria-label={`Remove ${material.filename}`}
            disabled={remove.isPending}
            onConfirm={() => remove.mutate()}
          >
            Remove
          </ConfirmButton>
        ) : (
          <span className="text-muted">In phase {material.phase_number}</span>
        )}
      </div>
      {material.error && <p className="mt-1 text-primary">{material.error}</p>}
      {remove.isError && <ErrorMessage>Couldn't remove the file. Try again.</ErrorMessage>}
    </li>
  );
}

function Status({ material }: { material: Material }) {
  switch (material.status) {
    case "uploading":
      return "Upload not finished";
    case "processing":
      return "Reading…";
    case "ready":
      return <span className="text-correct">Ready</span>;
    case "failed":
      return <span className="text-primary">Failed</span>;
  }
}
