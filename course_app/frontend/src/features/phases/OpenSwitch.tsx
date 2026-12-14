import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import type { Phase } from "./phases";

/** Opens a published phase to learners, or locks it again. */
export function OpenSwitch({ courseId, phase }: { courseId: string; phase: Phase }) {
  const queryClient = useQueryClient();
  const toggle = useMutation({
    mutationFn: (isOpen: boolean) =>
      unwrap(
        api.PUT("/api/v1/phases/{phase_id}/open", {
          params: { path: { phase_id: phase.id } },
          body: { is_open: isOpen },
        }),
      ),
    // Also refreshes the course map and the weekly challenge.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["courses", courseId] }),
  });
  const isOpen = toggle.isPending ? !phase.is_open : phase.is_open;

  return (
    <button
      type="button"
      role="switch"
      aria-checked={isOpen}
      aria-label={`Open phase ${phase.number} to learners`}
      disabled={toggle.isPending}
      onClick={() => toggle.mutate(!phase.is_open)}
      className="flex min-h-11 shrink-0 items-center gap-2 text-xs font-semibold"
    >
      <span className={isOpen ? "text-correct" : "text-muted"}>
        {toggle.isError ? "Try again" : isOpen ? "Open" : "Locked"}
      </span>
      <span
        className={`flex h-6 w-10 items-center rounded-full p-0.5 transition-colors ${isOpen ? "bg-correct" : "bg-border"}`}
      >
        <span
          className={`size-5 rounded-full bg-surface shadow transition-transform ${isOpen ? "translate-x-4" : ""}`}
        />
      </span>
    </button>
  );
}
