import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";

import { api, unwrap } from "../../api/client";
import { ConfirmButton } from "../../components/ConfirmButton";
import { ErrorMessage } from "../../components/ErrorMessage";
import { MaterialsSection } from "../materials/MaterialsSection";
import { PhasesSection } from "../phases/PhasesSection";
import { CourseForm } from "./CourseForm";
import { InviteSection } from "./InviteSection";
import { MembersSection } from "./MembersSection";
import { type Course, type CourseInput, coursesQuery, useCurrentCourse } from "./queries";

export function CoursePage() {
  const course = useCurrentCourse();
  // The surrounding shell already explains that the course is unavailable.
  if (!course) return null;

  return (
    <div className="flex flex-col gap-8">
      <h1 dir="auto" className="font-heading text-2xl font-bold">
        {course.title}
      </h1>
      {course.role !== "learner" && <MaterialsSection courseId={course.id} />}
      {course.role === "owner" ? (
        <>
          <PhasesSection courseId={course.id} />
          <InviteSection courseId={course.id} />
          <MembersSection courseId={course.id} />
          <EditCourse key={course.id} course={course} />
        </>
      ) : (
        <LeaveCourse courseId={course.id} />
      )}
    </div>
  );
}

function EditCourse({ course }: { course: Course }) {
  const queryClient = useQueryClient();
  const { mutate, isPending, isError, isSuccess } = useMutation({
    mutationFn: (body: CourseInput) =>
      unwrap(
        api.PATCH("/api/v1/courses/{course_id}", {
          params: { path: { course_id: course.id } },
          body,
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries(coursesQuery),
  });

  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-lg font-bold">Details</h2>
      {isError && <ErrorMessage>Couldn't save the changes. Try again.</ErrorMessage>}
      <CourseForm
        initial={course}
        submitLabel="Save changes"
        isPending={isPending}
        onSubmit={mutate}
      />
      {isSuccess && (
        <p role="status" className="text-sm text-correct">
          Saved
        </p>
      )}
    </section>
  );
}

function LeaveCourse({ courseId }: { courseId: string }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { mutate, isPending, isError } = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/courses/{course_id}/leave", {
          params: { path: { course_id: courseId } },
        }),
      ),
    onSuccess: async () => {
      // Move away first, because this page cannot show a course you have left.
      await navigate({ to: "/courses" });
      await queryClient.invalidateQueries(coursesQuery);
    },
  });

  return (
    <>
      {isError && <ErrorMessage>Couldn't leave the course. Try again.</ErrorMessage>}
      <ConfirmButton
        title="Leave this course?"
        text="You'll need a new invite to come back."
        confirmLabel="Leave"
        disabled={isPending}
        onConfirm={() => mutate()}
      >
        Leave course
      </ConfirmButton>
    </>
  );
}
