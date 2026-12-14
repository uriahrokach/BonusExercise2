import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Overview = components["schemas"]["ChallengeOverview"];
export type Sheet = components["schemas"]["Sheet"];
export type SheetProblem = components["schemas"]["SheetProblem"];
export type EntryResult = components["schemas"]["EntryOutput"];

export const challengeQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "challenge"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/courses/{course_id}/challenge", {
          params: { path: { course_id: courseId } },
        }),
      ),
    // Claude takes a few minutes to write it.
    refetchInterval: (query) => (query.state.data?.status === "waiting" ? 5000 : false),
  });

export const solutionsQuery = (challengeId: string) =>
  queryOptions({
    queryKey: ["challenges", challengeId, "solutions"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/challenges/{challenge_id}/solutions", {
          params: { path: { challenge_id: challengeId } },
        }),
      ),
  });

export function startChallenge(challengeId: string): Promise<Sheet> {
  return unwrap(
    api.POST("/api/v1/challenges/{challenge_id}/start", {
      params: { path: { challenge_id: challengeId } },
    }),
  );
}

/** "2d 6h", "3h 20m" or "12m". */
export function formatTimeLeft(until: string, now: number): string {
  const minutes = Math.max(0, Math.floor((Date.parse(until) - now) / 60000));
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${minutes % 60}m`;
  return `${minutes}m`;
}
