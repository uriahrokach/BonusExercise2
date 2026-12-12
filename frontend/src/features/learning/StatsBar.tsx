import { useQuery } from "@tanstack/react-query";

import { statsQuery } from "./queries";

export function StatsBar() {
  const { data: stats } = useQuery(statsQuery);
  if (!stats) return null;

  return (
    <div className="flex shrink-0 gap-3.5 font-bold">
      <Stat
        label="Days in a row"
        value={stats.streak}
        color="text-primary"
        icon="M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-3 2-4 2-6 2 1 3 2 3 4"
      />
      <Stat label="XP" value={stats.xp} color="text-xp" icon="M13 2L4 14h7l-1 8 9-12h-7z" />
    </div>
  );
}

interface StatProps {
  label: string;
  value: number;
  color: string;
  icon: string;
}

function Stat({ label, value, color, icon }: StatProps) {
  return (
    <div className={`flex items-center gap-1 ${color}`}>
      <svg
        className="size-4.5"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        role="img"
        aria-label={label}
      >
        <path d={icon} />
      </svg>
      {value.toLocaleString("en")}
    </div>
  );
}
