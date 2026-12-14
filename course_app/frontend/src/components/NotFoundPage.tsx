import { Link } from "@tanstack/react-router";

export function NotFoundPage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-3 p-5">
      <h1 className="font-heading text-2xl font-bold">Page not found</h1>
      <p className="text-sm text-muted">
        It may have moved, or you may no longer have access to this course.
      </p>
      <Link to="/courses" className="text-sm font-semibold text-primary">
        Go to your courses
      </Link>
    </main>
  );
}
