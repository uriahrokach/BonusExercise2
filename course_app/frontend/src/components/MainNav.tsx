import { Link } from "@tanstack/react-router";

const TABS = [
  { to: "/courses/$courseId", label: "Learn", icon: "M3 11l9-7 9 7v9h-6v-6H9v6H3z" },
  { to: "/courses/$courseId/review", label: "Review", icon: "M4 12a8 8 0 1 0 3-6.2M4 4v4h4" },
  {
    to: "/courses/$courseId/challenge",
    label: "Challenge",
    icon: "M8 4h8v5a4 4 0 0 1-8 0zM12 13v4M8 21h8M16 6h3v2a3 3 0 0 1-3 3M8 6H5v2a3 3 0 0 0 3 3",
  },
  {
    to: "/courses/$courseId/friends",
    label: "Friends",
    icon: "M12.5 8a3.5 3.5 0 1 1-7 0a3.5 3.5 0 0 1 7 0M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6",
  },
  {
    to: "/courses/$courseId/course",
    label: "Course",
    icon: "M12 16V4M7 9l5-5 5 5M4 16v4h16v-4",
  },
] as const;

/** At the bottom on a phone, and at the side on a larger screen. */
export function MainNav({ courseId }: { courseId: string }) {
  return (
    <nav
      aria-label="Main"
      className="flex justify-around border-t border-border bg-surface px-2 pt-2 pb-5 md:flex-col md:justify-start md:gap-4 md:border-e md:border-t-0 md:px-4 md:pt-6"
    >
      {TABS.map((tab) => (
        <Link
          key={tab.to}
          to={tab.to}
          params={{ courseId }}
          activeOptions={{ exact: true }}
          className="flex min-h-11 min-w-15 flex-col items-center gap-0.5 text-[11px]"
          activeProps={{ className: "font-semibold text-primary" }}
          inactiveProps={{ className: "font-medium text-muted" }}
        >
          <svg
            className="size-5.5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d={tab.icon} />
          </svg>
          {tab.label}
        </Link>
      ))}
    </nav>
  );
}
