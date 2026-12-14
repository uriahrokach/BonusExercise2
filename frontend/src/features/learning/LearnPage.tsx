import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";

import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { useCurrentCourse } from "../courses/queries";
import { type PathLesson, type PathUnit, pathQuery } from "./queries";

// Makes the path wind from side to side.
const OFFSETS = ["-translate-x-10", "translate-x-5", "translate-x-12", "translate-x-2"];

const ICONS = {
  done: "M5 12l5 5 9-10",
  open: "M8 5v14l11-7z",
  locked: "M5 11h14v10H5zM8 11V8a4 4 0 0 1 8 0v3",
};

export function LearnPage({ courseId }: { courseId: string }) {
  const { data: units, isError } = useQuery(pathQuery(courseId));

  if (isError) return <ErrorMessage>Couldn't load the lessons.</ErrorMessage>;
  if (!units) return null;
  if (units.length === 0) return <NoLessons courseId={courseId} />;
  // Each open phase has a next lesson; the page starts at the first one.
  const firstOpenId = units
    .flatMap((unit) => unit.lessons)
    .find((lesson) => lesson.state === "open")?.id;
  return (
    <div className="flex flex-col gap-8 overflow-x-hidden pb-4">
      {units.map((unit) => (
        <UnitPath key={unit.id} courseId={courseId} unit={unit} firstOpenId={firstOpenId} />
      ))}
    </div>
  );
}

function NoLessons({ courseId }: { courseId: string }) {
  const course = useCurrentCourse();

  return (
    <div className="flex flex-col gap-2">
      <h1 className="font-heading text-2xl font-bold">Learn</h1>
      <p className="text-sm text-muted">This course has no lessons yet.</p>
      {course?.role === "owner" && (
        <Link
          to="/courses/$courseId/course"
          params={{ courseId }}
          className="inline-flex min-h-11 items-center text-sm font-semibold text-primary"
        >
          Create lessons from your material
        </Link>
      )}
    </div>
  );
}

interface UnitPathProps {
  courseId: string;
  unit: PathUnit;
  firstOpenId: string | undefined;
}

function UnitPath({ courseId, unit, firstOpenId }: UnitPathProps) {
  return (
    <section className="flex flex-col gap-5">
      <div
        className={`rounded-2xl p-4 ${unit.phase_is_open ? "bg-primary text-surface" : "bg-border text-ink"}`}
      >
        <p className="text-xs font-semibold">
          PHASE {unit.phase_number}
          {!unit.phase_is_open && " · NOT OPEN YET"}
        </p>
        <h1 dir="auto" className="font-heading text-xl leading-tight font-bold">
          {unit.title}
        </h1>
      </div>
      <ol className="flex flex-col items-center gap-5">
        {unit.lessons.map((lesson, index) => (
          <li
            key={lesson.id}
            ref={lesson.id === firstOpenId ? scrollIntoView : undefined}
            className="flex w-full flex-col items-center gap-3"
          >
            {lesson.state === "open" && <NextLessonCard lesson={lesson} />}
            <div className={`relative ${OFFSETS[index % OFFSETS.length]}`}>
              {lesson.state === "open" && (
                <span className="absolute -inset-2.5 animate-ring rounded-full bg-primary-soft" />
              )}
              <LessonNode courseId={courseId} lesson={lesson} />
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function scrollIntoView(element: HTMLElement | null) {
  element?.scrollIntoView({ block: "center" });
}

function NextLessonCard({ lesson }: { lesson: PathLesson }) {
  return (
    <div className="rounded-xl border border-border bg-surface px-4 py-2.5 text-center">
      <p dir="auto" className="text-sm font-semibold">
        <MathText>{lesson.goal}</MathText>
      </p>
      <p className="text-xs text-muted">{lesson.exercises} exercises</p>
    </div>
  );
}

const NODE_STYLES = {
  done: "size-16 bg-correct text-surface shadow-[0_5px] shadow-correct-text",
  open: "relative size-20 bg-primary text-surface shadow-[0_6px] shadow-primary-shadow",
  locked: "size-16 bg-border text-muted",
};

function LessonNode({ courseId, lesson }: { courseId: string; lesson: PathLesson }) {
  const style = `flex items-center justify-center rounded-full ${NODE_STYLES[lesson.state]}`;
  const icon = (
    <svg
      className="size-7"
      viewBox="0 0 24 24"
      fill={lesson.state === "open" ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth="2.5"
      aria-hidden="true"
    >
      <path d={ICONS[lesson.state]} />
    </svg>
  );

  if (lesson.state === "locked") {
    return (
      <div role="img" aria-label={`Locked: ${lesson.goal}`} className={style}>
        {icon}
      </div>
    );
  }
  return (
    <Link
      to="/courses/$courseId/lessons/$lessonId"
      params={{ courseId, lessonId: lesson.id }}
      aria-label={`${lesson.state === "done" ? "Practise again" : "Start lesson"}: ${lesson.goal}`}
      className={style}
    >
      {icon}
    </Link>
  );
}
