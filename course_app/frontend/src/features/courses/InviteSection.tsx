import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { inviteQuery } from "./queries";

export function InviteSection({ courseId }: { courseId: string }) {
  const queryClient = useQueryClient();
  const { data: invite, isPending, isError } = useQuery(inviteQuery(courseId));
  const params = { path: { course_id: courseId } };
  const refresh = () => queryClient.invalidateQueries(inviteQuery(courseId));
  const create = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/courses/{course_id}/invites", { params })),
    onSuccess: refresh,
  });
  const cancel = useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/v1/courses/{course_id}/invites", { params })),
    onSuccess: refresh,
  });

  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-lg font-bold">Invite friends</h2>
      {(isError || create.isError || cancel.isError) && (
        <ErrorMessage>Something went wrong with the invite link. Try again.</ErrorMessage>
      )}
      {invite && (
        <>
          <InviteLink key={invite.token} token={invite.token} />
          <p className="text-sm text-muted">
            Anyone with this link can join until {new Date(invite.expires_at).toLocaleDateString()}.
          </p>
          <Button variant="secondary" disabled={cancel.isPending} onClick={() => cancel.mutate()}>
            Cancel link
          </Button>
        </>
      )}
      {!invite && !isPending && (
        <Button disabled={create.isPending} onClick={() => create.mutate()}>
          Create invite link
        </Button>
      )}
    </section>
  );
}

function InviteLink({ token }: { token: string }) {
  const [isCopied, setIsCopied] = useState(false);
  const link = `${window.location.origin}/join/${token}`;

  async function copy() {
    await navigator.clipboard.writeText(link);
    setIsCopied(true);
  }

  return (
    <div className="flex gap-2">
      <input
        readOnly
        aria-label="Invite link"
        value={link}
        onFocus={(event) => event.target.select()}
        className="min-h-11 min-w-0 flex-1 rounded-xl border border-border bg-surface px-3 text-sm"
      />
      <Button onClick={copy}>{isCopied ? "Copied" : "Copy"}</Button>
    </div>
  );
}
