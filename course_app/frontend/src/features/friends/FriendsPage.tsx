import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "../../api/client";
import { Button } from "../../components/Button";
import { ConfirmButton } from "../../components/ConfirmButton";
import { ErrorMessage } from "../../components/ErrorMessage";
import { Initial } from "../../components/Initial";
import { useCurrentCourse } from "../courses/queries";
import {
  type Activity,
  feedQuery,
  friendsQuery,
  leaderboardQuery,
  type Person,
  peopleQuery,
  type Visibility,
  visibilityQuery,
} from "./queries";

const VISIBILITIES: { value: Visibility; label: string }[] = [
  { value: "private", label: "Only me" },
  { value: "friends", label: "Friends" },
  { value: "course", label: "Everyone here" },
];

export function FriendsPage({ courseId }: { courseId: string }) {
  return (
    <div className="flex flex-col gap-6 pb-4">
      <h1 className="font-heading text-2xl font-bold">Friends</h1>
      <VisibilityPicker courseId={courseId} />
      <Requests courseId={courseId} />
      <LeaderboardView courseId={courseId} />
      <Feed courseId={courseId} />
      <People courseId={courseId} />
    </div>
  );
}

function VisibilityPicker({ courseId }: { courseId: string }) {
  const queryClient = useQueryClient();
  const { data } = useQuery(visibilityQuery(courseId));
  const change = useMutation({
    mutationFn: (visibility: Visibility) =>
      unwrap(
        api.PUT("/api/v1/courses/{course_id}/visibility", {
          params: { path: { course_id: courseId } },
          body: { visibility },
        }),
      ),
    onSuccess: (result) => queryClient.setQueryData(visibilityQuery(courseId).queryKey, result),
  });

  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-sm font-semibold">Who sees your progress in this course</h2>
      <div className="grid grid-cols-3 gap-1 rounded-xl bg-social-soft p-1">
        {VISIBILITIES.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={data?.visibility === option.value}
            disabled={!data || change.isPending}
            onClick={() => change.mutate(option.value)}
            className="min-h-11 rounded-lg text-sm font-semibold text-social-text aria-pressed:bg-surface aria-pressed:shadow-sm"
          >
            {option.label}
          </button>
        ))}
      </div>
      {change.isError && <ErrorMessage>Couldn't save it. Try again.</ErrorMessage>}
    </section>
  );
}

function Requests({ courseId }: { courseId: string }) {
  const { data: people = [] } = useQuery(friendsQuery);
  const incoming = people.filter((person) => person.relation === "incoming");

  if (incoming.length === 0) return null;
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-heading text-lg font-bold">Friend requests</h2>
      <ul className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
        {incoming.map((person) => (
          <PersonRow key={person.user_id} courseId={courseId} person={person} />
        ))}
      </ul>
    </section>
  );
}

function LeaderboardView({ courseId }: { courseId: string }) {
  const course = useCurrentCourse();
  const { data: board, isError } = useQuery(leaderboardQuery(courseId));

  if (isError) return <ErrorMessage>Couldn't load the leaderboard.</ErrorMessage>;
  if (!board) return null;
  return (
    <section className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="min-w-0 truncate font-heading text-lg font-bold">
          This week · <bdi>{course?.title}</bdi>
        </h2>
        <span className="shrink-0 text-xs text-muted">Resets Sunday</span>
      </div>
      <ol className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
        {board.standings.map((standing, index) => (
          <li
            key={standing.user_id}
            className={`flex min-h-12 items-center gap-3 text-sm ${standing.is_you ? "font-semibold" : ""}`}
          >
            <span className="w-5 text-center text-muted tabular-nums">{index + 1}</span>
            <Initial name={standing.display_name} />
            <span className="min-w-0 flex-1 truncate">
              {standing.is_you ? "You" : <bdi>{standing.display_name}</bdi>}
            </span>
            <span className="font-semibold text-xp tabular-nums">{standing.xp} XP</span>
          </li>
        ))}
      </ol>
      {board.hidden > 0 && (
        <p className="text-xs text-muted">
          {board.hidden === 1
            ? "1 member keeps their progress private"
            : `${board.hidden} members keep their progress private`}
        </p>
      )}
    </section>
  );
}

function Feed({ courseId }: { courseId: string }) {
  const { data: feed, isError } = useQuery(feedQuery(courseId));

  if (isError) return <ErrorMessage>Couldn't load the activity.</ErrorMessage>;
  if (!feed) return null;
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-heading text-lg font-bold">Activity</h2>
      {feed.length === 0 ? (
        <p className="text-sm text-muted">
          Finished lessons and challenges of the last two weeks show up here.
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {feed.map((activity) => (
            <ActivityRow
              key={`${activity.user_id}-${activity.finished_at}`}
              activity={activity}
            />
          ))}
        </ul>
      )}
    </section>
  );
}

function ActivityRow({ activity }: { activity: Activity }) {
  return (
    <li className="flex items-start gap-3 rounded-2xl border border-border bg-surface p-3 text-sm">
      <Initial name={activity.display_name} />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <p>
          <bdi className="font-semibold">{activity.is_you ? "You" : activity.display_name}</bdi>{" "}
          {activity.challenge_score === null ? (
            <>
              finished <bdi className="font-semibold">{activity.lesson_goal}</bdi>
              {activity.is_perfect && " with no mistakes"}
            </>
          ) : (
            <>
              scored <span className="font-semibold">{activity.challenge_score}</span> in the
              weekly challenge
            </>
          )}
        </p>
        <p className="text-xs text-muted">
          <bdi>{activity.challenge_score === null ? activity.unit_title : activity.lesson_goal}</bdi>{" "}
          · {timeAgo(activity.finished_at)}
        </p>
      </div>
    </li>
  );
}

function People({ courseId }: { courseId: string }) {
  const { data, isError } = useQuery(peopleQuery(courseId));
  // Requests have their own section above.
  const people = data?.filter((person) => person.relation !== "incoming") ?? [];

  if (isError) return <ErrorMessage>Couldn't load the people in this course.</ErrorMessage>;
  if (people.length === 0) return null;
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-heading text-lg font-bold">People in this course</h2>
      <ul className="divide-y divide-border rounded-2xl border border-border bg-surface px-4">
        {people.map((person) => (
          <PersonRow key={person.user_id} courseId={courseId} person={person} />
        ))}
      </ul>
    </section>
  );
}

function PersonRow({ courseId, person }: { courseId: string; person: Person }) {
  const queryClient = useQueryClient();
  const name = person.display_name;
  const path = { params: { path: { user_id: person.user_id } } };
  // Friendships change what the leaderboard and the feed show.
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries(friendsQuery),
      queryClient.invalidateQueries({ queryKey: ["courses", courseId] }),
    ]);
  const ask = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/friends", { body: { user_id: person.user_id } })),
    onSuccess: refresh,
  });
  const accept = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/friends/{user_id}/accept", path)),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/v1/friends/{user_id}", path)),
    onSuccess: refresh,
  });
  const block = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/friends/{user_id}/block", path)),
    onSuccess: refresh,
  });
  const isPending = [ask, accept, remove, block].some((mutation) => mutation.isPending);

  return (
    <li className="flex flex-col gap-1 py-2">
      <div className="flex min-h-11 items-center gap-3 text-sm">
        <Initial name={name} />
        {/* bdi keeps a Hebrew name next to its initial, not at the far end. */}
        <span className="min-w-0 flex-1 truncate font-medium">
          <bdi>{name}</bdi>
        </span>
        {person.relation === "none" && (
          <Button variant="secondary" disabled={isPending} onClick={() => ask.mutate()}>
            Add friend
          </Button>
        )}
        {person.relation === "incoming" && (
          <>
            <Button disabled={isPending} onClick={() => accept.mutate()}>
              Accept
            </Button>
            <Button variant="secondary" disabled={isPending} onClick={() => remove.mutate()}>
              Decline
            </Button>
          </>
        )}
        {person.relation === "outgoing" && (
          <Button variant="secondary" disabled={isPending} onClick={() => remove.mutate()}>
            Cancel request
          </Button>
        )}
        {person.relation === "friend" && (
          <ConfirmButton
            title={`Remove ${name} as a friend?`}
            text="If you share your progress only with friends, they stop seeing it."
            confirmLabel="Remove"
            disabled={isPending}
            onConfirm={() => remove.mutate()}
          >
            Remove
          </ConfirmButton>
        )}
        {person.relation === "blocked" ? (
          <Button variant="secondary" disabled={isPending} onClick={() => remove.mutate()}>
            Unblock
          </Button>
        ) : (
          <ConfirmButton
            title={`Block ${name}?`}
            text="They won't see your progress or be able to ask you to be friends. They aren't told."
            confirmLabel="Block"
            aria-label={`Block ${name}`}
            disabled={isPending}
            onConfirm={() => block.mutate()}
          >
            Block
          </ConfirmButton>
        )}
      </div>
      {[ask, accept, remove, block].some((mutation) => mutation.isError) && (
        <ErrorMessage>That didn't work. Try again.</ErrorMessage>
      )}
    </li>
  );
}

const relativeTime = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

function timeAgo(isoTime: string): string {
  const minutes = Math.round((Date.parse(isoTime) - Date.now()) / 60_000);
  if (minutes > -60) return relativeTime.format(minutes, "minute");
  const hours = Math.round(minutes / 60);
  if (hours > -24) return relativeTime.format(hours, "hour");
  return relativeTime.format(Math.round(hours / 24), "day");
}
