import { useMutation, useQueryClient, useSuspenseQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";

import { api, unwrap } from "../../api/client";
import { AccountBar } from "../../components/AccountBar";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { CourseForm } from "./CourseForm";
import { type CourseInput, coursesQuery } from "./queries";

export function CoursesPage() {
  const { data: courses } = useSuspenseQuery(coursesQuery);
  const [isCreating, setIsCreating] = useState(false);

  return (
    <main className="page mx-auto flex min-h-dvh max-w-md flex-col gap-6 p-5 md:max-w-2xl">
      <AccountBar />
      <h1 className="font-heading text-2xl font-bold">
        {courses.length > 0 ? "Your courses" : "Create your first course"}
      </h1>
      {courses.length === 0 && (
        <p className="text-sm text-muted">
          Joining a friend's course? Ask them for an invite link and open it here.
        </p>
      )}
      <ul className="flex flex-col gap-3">
        {courses.map((course) => (
          <li key={course.id}>
            <Link
              to="/courses/$courseId"
              params={{ courseId: course.id }}
              className="flex min-h-16 items-center justify-between gap-3 rounded-2xl border border-border bg-surface px-4"
            >
              <span dir="auto" className="truncate font-semibold">
                {course.title}
              </span>
              <span className="shrink-0 text-sm text-muted capitalize">{course.role}</span>
            </Link>
          </li>
        ))}
      </ul>
      {courses.length === 0 || isCreating ? (
        <NewCourse />
      ) : (
        <Button variant="secondary" onClick={() => setIsCreating(true)}>
          New course
        </Button>
      )}
    </main>
  );
}

function NewCourse() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { mutate, isPending, isError } = useMutation({
    mutationFn: (body: CourseInput) => unwrap(api.POST("/api/v1/courses", { body })),
    onSuccess: async (course) => {
      await queryClient.invalidateQueries(coursesQuery);
      await navigate({ to: "/courses/$courseId", params: { courseId: course.id } });
    },
  });

  return (
    <>
      {isError && <ErrorMessage>Couldn't create the course. Try again.</ErrorMessage>}
      <CourseForm submitLabel="Create course" isPending={isPending} onSubmit={mutate} />
    </>
  );
}
