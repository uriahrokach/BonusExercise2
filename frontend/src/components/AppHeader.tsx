import { useMutation, useQuery } from "@tanstack/react-query";

import { api } from "../api/client";
import { meQuery } from "../api/me";

async function logOut() {
  const { response } = await api.POST("/api/v1/auth/logout");
  if (!response.ok) throw new Error(`Logging out failed: ${response.status}`);
}

export function AppHeader() {
  const { data: me } = useQuery(meQuery);
  const { mutate, isPending, isError } = useMutation({
    mutationFn: logOut,
    // A full page load also clears the previous user's cached data.
    onSuccess: () => window.location.assign("/login"),
  });

  return (
    <header className="flex items-center justify-between border-b border-border bg-surface px-5 py-2">
      <span className="truncate text-sm font-semibold" dir="auto">
        {me?.display_name}
      </span>
      <button
        type="button"
        onClick={() => mutate()}
        disabled={isPending}
        className="min-h-11 shrink-0 ps-4 text-sm font-medium text-muted"
      >
        {isError ? "Couldn't log out. Try again" : "Log out"}
      </button>
    </header>
  );
}
