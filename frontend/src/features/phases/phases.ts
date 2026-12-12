import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Phase = components["schemas"]["PhaseOutput"];
export type Outline = components["schemas"]["Outline"];
export type UnitPlan = components["schemas"]["UnitPlan"];
export type LessonPlan = components["schemas"]["LessonPlan"];

const POLL_MILLISECONDS = 2000;

export const STATUS_LABELS: Record<Phase["status"], string> = {
  drafting: "Writing the outline…",
  review: "Ready for your review",
  approved: "Approved",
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
    // Keep checking only while the server is still writing an outline.
    refetchInterval: (query) =>
      query.state.data?.some((phase) => phase.status === "drafting") ? POLL_MILLISECONDS : false,
  });
