import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import { ErrorMessage } from "../../components/ErrorMessage";
import { inviteQuery, type Member, membersQuery } from "./queries";

export function MembersSection({ courseId }: { courseId: string }) {
  const { data: members = [], isError } = useQuery(membersQuery(courseId));

  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-lg font-bold">Members</h2>
      {isError && <ErrorMessage>Couldn't load the members.</ErrorMessage>}
      <ul className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
        {members.map((member) => (
          <MemberRow key={member.user_id} courseId={courseId} member={member} />
        ))}
      </ul>
    </section>
  );
}

function MemberRow({ courseId, member }: { courseId: string; member: Member }) {
  const queryClient = useQueryClient();
  const params = { path: { course_id: courseId, user_id: member.user_id } };
  const refresh = () => queryClient.invalidateQueries(membersQuery(courseId));
  const changeRole = useMutation({
    mutationFn: (role: "editor" | "learner") =>
      unwrap(
        api.PATCH("/api/v1/courses/{course_id}/members/{user_id}", { params, body: { role } }),
      ),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: () =>
      unwrap(api.DELETE("/api/v1/courses/{course_id}/members/{user_id}", { params })),
    onSuccess: async () => {
      await refresh();
      // The server also cancels the invite link, so they cannot rejoin with it.
      await queryClient.invalidateQueries(inviteQuery(courseId));
    },
  });

  function confirmAndRemove() {
    const question = `Remove ${member.display_name}? This also cancels the current invite link.`;
    if (window.confirm(question)) remove.mutate();
  }

  return (
    <li className="py-2">
      <div className="flex min-h-11 items-center gap-3 text-sm">
        <span dir="auto" className="min-w-0 flex-1 truncate font-medium">
          {member.display_name}
        </span>
        {member.role === "owner" ? (
          <span className="text-muted">Owner</span>
        ) : (
          <>
            <select
              aria-label={`Role of ${member.display_name}`}
              value={member.role}
              disabled={changeRole.isPending}
              onChange={(event) => changeRole.mutate(event.target.value as "editor" | "learner")}
              className="min-h-11 rounded-xl border border-border bg-surface px-2"
            >
              <option value="learner">Learner</option>
              <option value="editor">Editor</option>
            </select>
            <button
              type="button"
              aria-label={`Remove ${member.display_name}`}
              disabled={remove.isPending}
              onClick={confirmAndRemove}
              className="min-h-11 font-semibold text-primary"
            >
              Remove
            </button>
          </>
        )}
      </div>
      {(changeRole.isError || remove.isError) && (
        <ErrorMessage>Couldn't save that change. Try again.</ErrorMessage>
      )}
    </li>
  );
}
