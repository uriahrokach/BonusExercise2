import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type PathUnit = components["schemas"]["PathUnit"];
export type PathLesson = components["schemas"]["PathLesson"];
export type Run = components["schemas"]["RunOutput"];
export type AnswerResult = components["schemas"]["AnswerResult"];

export const pathQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "path"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/courses/{course_id}/path", {
          params: { path: { course_id: courseId } },
        }),
      ),
  });

export const statsQuery = queryOptions({
  queryKey: ["me", "stats"],
  queryFn: () => unwrap(api.GET("/api/v1/me/stats")),
});

/** Starts a run. A query rather than a mutation, so that opening the page starts only one. */
export const runQuery = (lessonId: string) =>
  queryOptions({
    queryKey: ["runs", lessonId],
    queryFn: () =>
      unwrap(
        api.POST("/api/v1/lessons/{lesson_id}/runs", {
          params: { path: { lesson_id: lessonId } },
        }),
      ),
    // Never start another one in the background, but do when the lesson is opened again.
    staleTime: Infinity,
    gcTime: 0,
  });
