import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { FIELD_STYLE } from "../../components/fieldStyle";
import { Sheet } from "../../components/Sheet";
import type { Phase } from "./phases";

interface FeedbackSheetProps {
  courseId: string;
  phase: Phase;
  initialFeedback?: string;
  onClose: () => void;
}

export function FeedbackSheet({
  courseId,
  phase,
  initialFeedback = "",
  onClose,
}: FeedbackSheetProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [feedback, setFeedback] = useState(initialFeedback);
  const send = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/phases/{phase_id}/feedback", {
          params: { path: { phase_id: phase.id } },
          body: { feedback },
        }),
      ),
  });

  async function openPhase(newVersion: Phase) {
    await queryClient.invalidateQueries({ queryKey: ["courses", courseId] });
    await navigate({
      to: "/courses/$courseId/phases/$phaseId",
      params: { courseId, phaseId: newVersion.id },
    });
  }

  return (
    <Sheet title="What should change?" onClose={onClose}>
      {(close) => (
        <>
          <label className="flex flex-col gap-1.5 text-sm font-semibold">
            Your feedback for Claude
            <textarea
              rows={5}
              maxLength={2000}
              dir="auto"
              value={feedback}
              onChange={(event) => setFeedback(event.target.value)}
              placeholder="Lesson 4 is too easy. Add a lesson about conditional probability."
              className={`py-2 ${FIELD_STYLE}`}
            />
          </label>
          <p className="text-sm text-muted">
            Claude rewrites only the lessons your feedback is about and keeps the rest. Phase{" "}
            {phase.number} stays until the new version is ready, and lessons people finished stay
            finished. This uses your Claude plan or API credit.
          </p>
          {send.isError && <ErrorMessage>Couldn't send it. Try again.</ErrorMessage>}
          <Button
            disabled={!feedback.trim() || send.isPending}
            onClick={() =>
              send.mutate(undefined, {
                onSuccess: async (newVersion) => {
                  await close();
                  await openPhase(newVersion);
                },
              })
            }
          >
            Send to Claude
          </Button>
        </>
      )}
    </Sheet>
  );
}
