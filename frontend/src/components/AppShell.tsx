import { Link, Outlet } from "@tanstack/react-router";

import { useCurrentCourse } from "../features/courses/queries";
import { StatsBar } from "../features/learning/StatsBar";
import { BottomNav } from "./BottomNav";
import { NotFoundPage } from "./NotFoundPage";

export function AppShell() {
  const course = useCurrentCourse();
  if (!course) return <NotFoundPage />;

  return (
    <div className="mx-auto flex h-dvh max-w-md flex-col">
      <header className="flex items-center justify-between gap-3 border-b border-border bg-surface px-5 py-2">
        <Link
          to="/courses"
          aria-label={`Switch course. Current course: ${course.title}`}
          className="inline-flex min-h-11 min-w-0 items-center gap-2 rounded-xl border border-border px-3 text-sm font-semibold"
        >
          <span dir="auto" className="truncate">
            {course.title}
          </span>
          <svg
            className="size-3.5 shrink-0 text-muted"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d="M6 9l6 6 6-6" />
          </svg>
        </Link>
        <StatsBar />
      </header>
      <main className="flex-1 overflow-y-auto p-5">
        <Outlet />
      </main>
      <BottomNav courseId={course.id} />
    </div>
  );
}
