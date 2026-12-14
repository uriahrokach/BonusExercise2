import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Phase = components["schemas"]["PhaseOutput"];
export type Unit = components["schemas"]["UnitOutput"];

// The statuses in which the AI is at work.
const WORKING: Phase["status"][] = ["drafting", "building"];
const POLL_MILLISECONDS = 2000;

export const STATUS_LABELS: Record<Phase["status"], string> = {
  drafting: "Planning the lessons…",
  building: "Writing the lessons…",
  published: "Published",
  failed: "Stopped",
  archived: "Removed",
};

/** Two phases share a number while one is being built to replace the other. */
export function getPhaseName(phase: Phase, phases: Phase[]): string {
  const isReplacement =
    phase.status !== "published" &&
    phases.some((other) => other.status === "published" && other.number === phase.number);
  return `Phase ${phase.number}${isReplacement ? " (new version)" : ""}`;
}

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
