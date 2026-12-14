import type { QueryClient } from "@tanstack/react-query";
import {
  createRootRouteWithContext,
  createRoute,
  createRouter,
  Outlet,
  redirect,
} from "@tanstack/react-router";

import { meQuery } from "./api/me";
import { AppShell } from "./components/AppShell";
import { LoadFailedPage } from "./components/LoadFailedPage";
import { LoadingPage } from "./components/LoadingPage";
import { LoginPage } from "./components/LoginPage";
import { NotFoundPage } from "./components/NotFoundPage";
import { ChallengePage } from "./features/challenge/ChallengePage";
import { ChallengeFailedPage, ChallengePlayPage } from "./features/challenge/ChallengePlayPage";
import { startChallenge } from "./features/challenge/queries";
import { SolutionsPage } from "./features/challenge/SolutionsPage";
import { CoursePage } from "./features/courses/CoursePage";
import { CoursesPage } from "./features/courses/CoursesPage";
import { JoinPage } from "./features/courses/JoinPage";
import { type Course, coursesQuery } from "./features/courses/queries";
import { FriendsPage } from "./features/friends/FriendsPage";
import { LearnPage } from "./features/learning/LearnPage";
import { LessonFailedPage, LessonPage } from "./features/learning/LessonPage";
import { pathQuery, startRun, statsQuery } from "./features/learning/queries";
import { materialsQuery } from "./features/materials/materials";
import { PhasePage } from "./features/phases/PhasePage";
import { phasesQuery } from "./features/phases/phases";
import { reviewQuery, startReview } from "./features/review/queries";
import { ReviewPage } from "./features/review/ReviewPage";
import { getPageTransition } from "./transitions";

const rootRoute = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  notFoundComponent: NotFoundPage,
});

const loginRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/login",
  validateSearch: (search): { failed?: boolean; next?: string } => ({
    failed: search.failed === true || undefined,
    next: typeof search.next === "string" ? search.next : undefined,
  }),
  beforeLoad: async ({ context }) => {
    const me = await context.queryClient.ensureQueryData(meQuery);
    if (me) throw redirect({ to: "/" });
  },
  component: () => {
    const { failed = false, next = "/" } = loginRoute.useSearch();
    return <LoginPage failed={failed} next={next} />;
  },
});

// Every page below requires a signed-in user.
const signedInRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: "signed-in",
  beforeLoad: async ({ context, location }) => {
    const me = await context.queryClient.ensureQueryData(meQuery);
    if (!me) throw redirect({ to: "/login", search: { next: location.href } });
  },
  component: Outlet,
});

const homeRoute = createRoute({
  getParentRoute: () => signedInRoute,
  path: "/",
  beforeLoad: async ({ context }) => {
    const [course] = await context.queryClient.ensureQueryData(coursesQuery);
    if (!course) throw redirect({ to: "/courses" });
    throw redirect({ to: "/courses/$courseId", params: { courseId: course.id } });
  },
});

const coursesRoute = createRoute({
  getParentRoute: () => signedInRoute,
  path: "/courses",
  loader: ({ context }) => context.queryClient.ensureQueryData(coursesQuery),
  component: CoursesPage,
});

const joinRoute = createRoute({
  getParentRoute: () => signedInRoute,
  path: "/join/$token",
  component: () => <JoinPage token={joinRoute.useParams().token} />,
});

const courseRoute = createRoute({
  getParentRoute: () => signedInRoute,
  path: "/courses/$courseId",
  loader: ({ context }) =>
    Promise.all([
      context.queryClient.ensureQueryData(coursesQuery),
      context.queryClient.ensureQueryData(statsQuery),
    ]),
  component: AppShell,
});

const lessonRoute = createRoute({
  getParentRoute: () => signedInRoute,
  path: "/courses/$courseId/lessons/$lessonId",
  // Each visit starts one new run, so only opening the page may load it.
  preload: false,
  gcTime: 0,
  shouldReload: false,
  loader: async ({ context, params }) => {
    const [run] = await Promise.all([
      startRun(params.lessonId),
      context.queryClient.ensureQueryData(coursesQuery),
    ]);
    return run;
  },
  component: () => {
    const run = lessonRoute.useLoaderData();
    return <LessonPage key={run.id} courseId={lessonRoute.useParams().courseId} run={run} />;
  },
  errorComponent: () => <LessonFailedPage {...lessonRoute.useParams()} />,
});

const reviewPlayRoute = createRoute({
  getParentRoute: () => signedInRoute,
  path: "/courses/$courseId/review/play",
  // Each visit starts one new review, so only opening the page may load it.
  preload: false,
  gcTime: 0,
  shouldReload: false,
  loader: async ({ context, params }) => {
    const [run] = await Promise.all([
      startReview(params.courseId),
      context.queryClient.ensureQueryData(coursesQuery),
    ]);
    return run;
  },
  component: () => {
    const run = reviewPlayRoute.useLoaderData();
    return <LessonPage key={run.id} courseId={reviewPlayRoute.useParams().courseId} run={run} />;
  },
  errorComponent: () => <LessonFailedPage {...reviewPlayRoute.useParams()} isReview />,
});

const challengePlayRoute = createRoute({
  getParentRoute: () => signedInRoute,
  path: "/courses/$courseId/challenges/$challengeId",
  // Opening the page starts the clock, so nothing else may load it.
  preload: false,
  gcTime: 0,
  shouldReload: false,
  loader: async ({ context, params }) => {
    const [sheet] = await Promise.all([
      startChallenge(params.challengeId),
      context.queryClient.ensureQueryData(coursesQuery),
    ]);
    return sheet;
  },
  component: () => (
    <ChallengePlayPage
      courseId={challengePlayRoute.useParams().courseId}
      sheet={challengePlayRoute.useLoaderData()}
    />
  ),
  errorComponent: () => <ChallengeFailedPage {...challengePlayRoute.useParams()} />,
});

const solutionsRoute = createRoute({
  getParentRoute: () => courseRoute,
  path: "/challenge/$challengeId/solutions",
  component: () => <SolutionsPage {...solutionsRoute.useParams()} />,
});

const phaseRoute = createRoute({
  getParentRoute: () => courseRoute,
  path: "/phases/$phaseId",
  component: () => <PhasePage {...phaseRoute.useParams()} />,
});

const routeTree = rootRoute.addChildren([
  loginRoute,
  signedInRoute.addChildren([
    homeRoute,
    coursesRoute,
    joinRoute,
    lessonRoute,
    reviewPlayRoute,
    challengePlayRoute,
    courseRoute.addChildren([
      createRoute({
        getParentRoute: () => courseRoute,
        path: "/",
        loader: ({ context, params }) =>
          context.queryClient.ensureQueryData(pathQuery(params.courseId)),
        component: () => <LearnPage {...courseRoute.useParams()} />,
      }),
      createRoute({
        getParentRoute: () => courseRoute,
        path: "/review",
        loader: ({ context, params }) =>
          context.queryClient.ensureQueryData(reviewQuery(params.courseId)),
        component: () => <ReviewPage {...courseRoute.useParams()} />,
      }),
      createRoute({
        getParentRoute: () => courseRoute,
        path: "/challenge",
        component: () => <ChallengePage {...courseRoute.useParams()} />,
      }),
      solutionsRoute,
      createRoute({
        getParentRoute: () => courseRoute,
        path: "/friends",
        component: () => <FriendsPage {...courseRoute.useParams()} />,
      }),
      createRoute({
        getParentRoute: () => courseRoute,
        path: "/course",
        loader: async ({ context: { queryClient }, params: { courseId } }) => {
          const courses = await queryClient.ensureQueryData(coursesQuery);
          if (courses.find((course: Course) => course.id === courseId)?.role !== "owner") return;
          await Promise.all([
            queryClient.ensureQueryData(materialsQuery(courseId)),
            queryClient.ensureQueryData(phasesQuery(courseId)),
          ]);
        },
        component: CoursePage,
      }),
      phaseRoute,
    ]),
  ]),
]);

export function buildRouter(queryClient: QueryClient) {
  return createRouter({
    routeTree,
    context: { queryClient },
    defaultErrorComponent: LoadFailedPage,
    // Loads a page when its link is touched or pointed at, so it opens at once.
    defaultPreload: "intent",
    defaultPendingMs: 200,
    defaultPendingComponent: LoadingPage,
    defaultViewTransition: { types: getPageTransition },
  });
}

declare module "@tanstack/react-router" {
  interface Register {
    router: ReturnType<typeof buildRouter>;
  }
}
