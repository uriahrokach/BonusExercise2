import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";

import { ApiError, api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { coursesQuery, invitedCourseQuery } from "./queries";

export function JoinPage({ token }: { token: string }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { data: course, error } = useQuery({ ...invitedCourseQuery(token), retry: false });
  const { mutate, isPending, isError } = useMutation({
    mutationFn: () =>
      unwrap(api.POST("/api/v1/invites/{token}/accept", { params: { path: { token } } })),
    onSuccess: async (joined) => {
      await queryClient.invalidateQueries(coursesQuery);
      await navigate({ to: "/courses/$courseId", params: { courseId: joined.id } });
    },
  });

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-5 p-5">
      {error && (
        <>
          <ErrorMessage>
            {error instanceof ApiError && error.status === 404
              ? "This invite link has expired or was cancelled. Ask your friend for a new one."
              : "Couldn't open the invite. Reload the page to try again."}
          </ErrorMessage>
          <Link to="/courses" className="text-center text-sm font-semibold text-primary">
            Go to your courses
          </Link>
        </>
      )}
      {course && (
        <>
          <div>
            <p className="text-muted">You're invited to join</p>
            <h1 dir="auto" className="mt-1 font-heading text-3xl font-bold">
              {course.title}
            </h1>
          </div>
          {isError && <ErrorMessage>Couldn't join the course. Try again.</ErrorMessage>}
          <Button disabled={isPending} onClick={() => mutate()}>
            Join course
          </Button>
        </>
      )}
    </main>
  );
}
