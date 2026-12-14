import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Material = components["schemas"]["MaterialOutput"];
export type MaterialKind = components["schemas"]["MaterialKind"];

export const ACCEPTED_FILES = ".pdf,.docx,.pptx,.md,.txt";
export const MAX_FILE_BYTES = 50 * 1024 * 1024;

const POLL_MILLISECONDS = 2000;

export const KIND_LABELS: Record<MaterialKind, string> = {
  lecture: "Lecture",
  tirgul: "Tirgul",
  homework: "Homework",
  exam: "Exam",
  notes: "Notes",
};

export const materialsQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "materials"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/courses/{course_id}/materials", {
          params: { path: { course_id: courseId } },
        }),
      ),
    // Keep checking only while the server is still reading a file.
    refetchInterval: (query) =>
      query.state.data?.some((material) => material.status === "processing")
        ? POLL_MILLISECONDS
        : false,
  });

export async function uploadMaterial(
  courseId: string,
  file: File,
  kind: MaterialKind,
  week: number,
): Promise<void> {
  const upload = await unwrap(
    api.POST("/api/v1/courses/{course_id}/materials", {
      params: { path: { course_id: courseId } },
      body: { filename: file.name, size_bytes: file.size, kind, week },
    }),
  );
  // The link is signed for exactly this content type.
  const response = await fetch(upload.url, {
    method: "PUT",
    headers: { "Content-Type": "application/octet-stream" },
    body: file,
  });
  if (!response.ok) throw new Error(`Uploading ${file.name} failed: ${response.status}`);
  await unwrap(
    api.POST("/api/v1/materials/{material_id}/complete", {
      params: { path: { material_id: upload.material_id } },
    }),
  );
}
