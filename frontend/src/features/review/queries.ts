import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";
import type { Run } from "../learning/queries";

export type Idea = components["schemas"]["IdeaOutput"];
export type Move = components["schemas"]["Move"];

export const reviewQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "review"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/courses/{course_id}/review", {
          params: { path: { course_id: courseId } },
        }),
      ),
  });

export function startReview(courseId: string): Promise<Run> {
  return unwrap(
    api.POST("/api/v1/courses/{course_id}/review/runs", {
      params: { path: { course_id: courseId } },
    }),
  );
}

export const BOXES = 5;

export type Strength = "Needs work" | "Learning" | "Strong";

export function findStrength(box: number): Strength {
  if (box === 1) return "Needs work";
  return box <= 3 ? "Learning" : "Strong";
}

/** "Today", "Tomorrow" or "In 12 days", counted in whole calendar days. */
export function formatDue(dueAt: string | null | undefined): string {
  if (!dueAt) return "Today";
  const startOfDay = (date: Date) => new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const days = Math.round(
    (startOfDay(new Date(dueAt)).getTime() - startOfDay(new Date()).getTime()) / 86_400_000,
  );
  if (days <= 0) return "Today";
  return days === 1 ? "Tomorrow" : `In ${days} days`;
}
