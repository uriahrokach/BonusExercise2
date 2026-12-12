import { Outlet } from "@tanstack/react-router";

import { AppHeader } from "./AppHeader";
import { BottomNav } from "./BottomNav";

export function AppShell() {
  return (
    <div className="mx-auto flex h-dvh max-w-md flex-col">
      <AppHeader />
      <main className="flex-1 overflow-y-auto p-5">
        <Outlet />
      </main>
      <BottomNav />
    </div>
  );
}
