import { createRootRoute, createRoute, createRouter } from "@tanstack/react-router";

import { AppShell } from "./components/AppShell";
import { PlaceholderPage } from "./components/PlaceholderPage";

const rootRoute = createRootRoute({
  component: AppShell,
  notFoundComponent: () => <PlaceholderPage title="Page not found" />,
});

const routeTree = rootRoute.addChildren([
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/",
    component: () => <PlaceholderPage title="Learn" />,
  }),
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/review",
    component: () => <PlaceholderPage title="Review" />,
  }),
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/challenge",
    component: () => <PlaceholderPage title="Challenge" />,
  }),
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/friends",
    component: () => <PlaceholderPage title="Friends" />,
  }),
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/course",
    component: () => <PlaceholderPage title="Course" />,
  }),
]);

export const router = createRouter({ routeTree });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
