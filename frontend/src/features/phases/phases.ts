import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Phase = components["schemas"]["PhaseOutput"];
export type Outline = components["schemas"]["Outline"];
export type UnitPlan = components["schemas"]["UnitPlan"];
export type LessonPlan = components["schemas"]["LessonPlan"];

// The statuses in which the AI is at work.
const WORKING: Phase["status"][] = ["drafting", "building"];
const POLL_MILLISECONDS = 2000;

export const STATUS_LABELS: Record<Phase["status"], string> = {
  drafting: "Writing the outline…",
  review: "Ready for your review",
  building: "Writing the lessons…",
  published: "Published",
  failed: "Stopped",
};

export const phasesQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "phases"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/courses/{course_id}/phases", {
          params: { path: { course_id: courseId } },
        }),
      ),
    // Keep checking only while there is progress to see.
    refetchInterval: (query) =>
      query.state.data?.some((phase) => WORKING.includes(phase.status))
        ? POLL_MILLISECONDS
        : false,
  });
