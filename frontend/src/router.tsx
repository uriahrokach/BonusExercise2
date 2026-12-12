import type { QueryClient } from "@tanstack/react-query";
import {
  createRootRouteWithContext,
  createRoute,
  createRouter,
  redirect,
} from "@tanstack/react-router";

import { meQuery } from "./api/me";
import { AppShell } from "./components/AppShell";
import { LoadFailedPage } from "./components/LoadFailedPage";
import { LoginPage } from "./components/LoginPage";
import { PlaceholderPage } from "./components/PlaceholderPage";

const rootRoute = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  notFoundComponent: () => <PlaceholderPage title="Page not found" />,
});

const loginRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/login",
  validateSearch: (search): { failed?: boolean } => ({
    failed: search.failed === true || undefined,
  }),
  beforeLoad: async ({ context }) => {
    const me = await context.queryClient.ensureQueryData(meQuery);
    if (me) throw redirect({ to: "/" });
  },
  component: () => <LoginPage failed={loginRoute.useSearch().failed ?? false} />,
});

// Every page inside the shell requires a signed-in user.
const shellRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: "shell",
  beforeLoad: async ({ context }) => {
    const me = await context.queryClient.ensureQueryData(meQuery);
    if (!me) throw redirect({ to: "/login" });
  },
  component: AppShell,
});

const routeTree = rootRoute.addChildren([
  loginRoute,
  shellRoute.addChildren([
    createRoute({
      getParentRoute: () => shellRoute,
      path: "/",
      component: () => <PlaceholderPage title="Learn" />,
    }),
    createRoute({
      getParentRoute: () => shellRoute,
      path: "/review",
      component: () => <PlaceholderPage title="Review" />,
    }),
    createRoute({
      getParentRoute: () => shellRoute,
      path: "/challenge",
      component: () => <PlaceholderPage title="Challenge" />,
    }),
    createRoute({
      getParentRoute: () => shellRoute,
      path: "/friends",
      component: () => <PlaceholderPage title="Friends" />,
    }),
    createRoute({
      getParentRoute: () => shellRoute,
      path: "/course",
      component: () => <PlaceholderPage title="Course" />,
    }),
  ]),
]);

export function buildRouter(queryClient: QueryClient) {
  return createRouter({
    routeTree,
    context: { queryClient },
    defaultErrorComponent: LoadFailedPage,
  });
}

declare module "@tanstack/react-router" {
  interface Register {
    router: ReturnType<typeof buildRouter>;
  }
}
