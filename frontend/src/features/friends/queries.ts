import { queryOptions } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Person = components["schemas"]["Person"];
export type Visibility = components["schemas"]["Visibility"];
export type Leaderboard = components["schemas"]["Leaderboard"];
export type Activity = components["schemas"]["Activity"];

export const friendsQuery = queryOptions({
  queryKey: ["friends"],
  queryFn: () => unwrap(api.GET("/api/v1/friends")),
});

const inCourse = (courseId: string) => ({ params: { path: { course_id: courseId } } });

export const peopleQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "people"],
    queryFn: () => unwrap(api.GET("/api/v1/courses/{course_id}/people", inCourse(courseId))),
  });

export const visibilityQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "visibility"],
    queryFn: () =>
      unwrap(api.GET("/api/v1/courses/{course_id}/visibility", inCourse(courseId))),
  });

export const leaderboardQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "leaderboard"],
    queryFn: () =>
      unwrap(api.GET("/api/v1/courses/{course_id}/leaderboard", inCourse(courseId))),
  });

export const feedQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "feed"],
    queryFn: () => unwrap(api.GET("/api/v1/courses/{course_id}/feed", inCourse(courseId))),
  });
