import type { ParsedLocation } from "@tanstack/react-router";
import { flushSync } from "react-dom";

// The animation of each type is in index.css.

/** How to move between two pages: the way back reverses the way there. */
export function getPageTransition(change: {
  fromLocation?: ParsedLocation;
  toLocation: ParsedLocation;
  pathChanged: boolean;
}): string[] | false {
  const { fromLocation, toLocation, pathChanged } = change;
  if (!fromLocation || !pathChanged) return false;
  if (toLocation.pathname.includes("/lessons/")) return ["open-lesson"];
  if (fromLocation.pathname.includes("/lessons/")) return ["close-lesson"];
  if (toLocation.pathname.includes("/phases/")) return ["forward"];
  if (fromLocation.pathname.includes("/phases/")) return ["back"];
  return [];
}

/** Update the lesson, moving from the question on screen to the next one. */
export function moveToNextQuestion(update: () => void) {
  if (!CSS.supports("selector(:active-view-transition-type(a))")) {
    update();
    return;
  }
  document.startViewTransition({ update: () => flushSync(update), types: ["next"] });
}
