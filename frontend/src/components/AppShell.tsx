import { Outlet } from "@tanstack/react-router";

import { BottomNav } from "./BottomNav";
import { ServerStatus } from "./ServerStatus";

export function AppShell() {
  return (
    <div className="mx-auto flex h-dvh max-w-md flex-col">
      <ServerStatus />
      <main className="flex-1 overflow-y-auto p-5">
        <Outlet />
      </main>
      <BottomNav />
    </div>
  );
}
