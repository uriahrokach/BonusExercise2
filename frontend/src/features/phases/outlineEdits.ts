import type { LessonPlan, UnitPlan } from "./phases";

export function replaceAt<T>(items: T[], index: number, item: T): T[] {
  return items.map((current, position) => (position === index ? item : current));
}

export function removeAt<T>(items: T[], index: number): T[] {
  return items.filter((_, position) => position !== index);
}

export function moveUp<T>(items: T[], index: number): T[] {
  return [
    ...items.slice(0, index - 1),
    ...items.slice(index, index + 1),
    ...items.slice(index - 1, index),
    ...items.slice(index + 1),
  ];
}

/** Join an item into the one above it. */
export function mergeUp<T>(items: T[], index: number, merge: (above: T, below: T) => T): T[] {
  const above = items[index - 1];
  const below = items[index];
  if (!above || !below) return items;
  return removeAt(replaceAt(items, index - 1, merge(above, below)), index);
}

export function mergeUnits(above: UnitPlan, below: UnitPlan): UnitPlan {
  return { ...above, lessons: [...above.lessons, ...below.lessons] };
}

export function mergeLessons(above: LessonPlan, below: LessonPlan): LessonPlan {
  return {
    goal: above.goal,
    concept_tags: union(above.concept_tags, below.concept_tags),
    source_chunk_ids: union(above.source_chunk_ids, below.source_chunk_ids),
  };
}

function union(first: string[], second: string[]): string[] {
  return [...new Set([...first, ...second])];
}
