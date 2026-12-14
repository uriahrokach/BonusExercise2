import { queryOptions, useSuspenseQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";

import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Course = components["schemas"]["CourseOutput"];
export type CourseInput = components["schemas"]["CourseInput"];
export type Member = components["schemas"]["Member"];

export const coursesQuery = queryOptions({
  queryKey: ["courses"],
  queryFn: () => unwrap(api.GET("/api/v1/courses")),
});

export const membersQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "members"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/courses/{course_id}/members", {
          params: { path: { course_id: courseId } },
        }),
      ),
  });

export const inviteQuery = (courseId: string) =>
  queryOptions({
    queryKey: ["courses", courseId, "invite"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/courses/{course_id}/invites", {
          params: { path: { course_id: courseId } },
        }),
      ),
  });

export const invitedCourseQuery = (token: string) =>
  queryOptions({
    queryKey: ["invites", token],
    queryFn: () => unwrap(api.GET("/api/v1/invites/{token}", { params: { path: { token } } })),
  });

/** The course in the current address, if the user is a member of it. */
export function useCurrentCourse(): Course | undefined {
  const { courseId } = useParams({ strict: false });
  const { data: courses } = useSuspenseQuery(coursesQuery);
  return courses.find((course) => course.id === courseId);
}
