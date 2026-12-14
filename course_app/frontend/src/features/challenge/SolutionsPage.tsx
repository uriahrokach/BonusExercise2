import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";

import type { components } from "../../api/schema";
import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { RichText } from "../../components/RichText";
import { Exercise } from "../../exercises";
import { useCurrentCourse } from "../courses/queries";
import { asFormula } from "../learning/AnswerFeedback";
import { solutionsQuery } from "./queries";

type SolutionStep = components["schemas"]["SolutionStep"];

const RESULTS = {
  right: { label: "You got it right", style: "text-correct" },
  wrong: { label: "You got it wrong", style: "text-primary" },
  unanswered: { label: "You didn't answer it", style: "text-muted" },
};

export function SolutionsPage({ courseId, challengeId }: { courseId: string; challengeId: string }) {
  const isHebrew = useCurrentCourse()?.language === "he";
  const { data: solutions, isError } = useQuery(solutionsQuery(challengeId));

  if (isError) return <ErrorMessage>Couldn't load the solutions.</ErrorMessage>;
  if (!solutions) return null;
  return (
    <div className="flex flex-col gap-6 pb-4">
      <div className="flex flex-col gap-1">
        <Link
          to="/courses/$courseId/challenge"
          params={{ courseId }}
          className="inline-flex min-h-11 items-center text-sm font-semibold text-primary"
        >
          Back to the challenge
        </Link>
        <h1 dir={isHebrew ? "rtl" : "ltr"} className="font-heading text-2xl font-bold">
          <MathText>{solutions.title}</MathText>
        </h1>
        <p className="text-sm text-muted">
          {solutions.your_score === null ? "You didn't take it" : `You scored ${solutions.your_score}`}
          {" · "}
          {solutions.entries === 1 ? "1 person took it" : `${solutions.entries} people took it`}
        </p>
      </div>
      {solutions.problems.map((problem, number) => (
        <section
          key={number}
          dir={isHebrew ? "rtl" : "ltr"}
          className="flex flex-col gap-4 rounded-2xl border border-border bg-surface p-4"
        >
          <h2 className="font-heading text-lg font-bold">
            {number + 1}. <MathText>{problem.title}</MathText>
          </h2>
          <div className="rounded-xl bg-background p-3 text-sm leading-relaxed">
            <RichText>{problem.setup}</RichText>
          </div>
          {problem.steps.map((step, index) => (
            <Step key={index} number={index} step={step} />
          ))}
          <details className="rounded-xl bg-correct-soft px-3 text-sm text-correct-text">
            <summary className="min-h-11 content-center font-semibold">Worked solution</summary>
            <div className="pb-3 leading-relaxed">
              <RichText>{problem.solution}</RichText>
            </div>
          </details>
        </section>
      ))}
    </div>
  );
}

function Step({ number, step }: { number: number; step: SolutionStep }) {
  const result = RESULTS[step.your_result];
  return (
    <div className="flex flex-col gap-3 border-t border-border pt-4">
      <p dir="ltr" className="flex justify-between gap-2 text-xs font-bold tracking-wide uppercase">
        <span className="text-muted">Step {number + 1}</span>
        <span className={result.style}>{result.label}</span>
      </p>
      {/* Shown answered, so the right answer is marked. */}
      <Exercise content={step.content} onChange={() => {}} solution={step.correct_response} />
      {step.correct_response.type === "fill_blank" && (
        <p className="text-sm font-semibold text-correct-text">
          Answer:{" "}
          <bdi>
            <MathText>{asFormula(step.correct_response.text)}</MathText>
          </bdi>
        </p>
      )}
      <div className="text-sm leading-relaxed">
        <RichText>{step.explanation}</RichText>
      </div>
      {step.percent_right !== null && (
        <p dir="ltr" className="text-xs text-muted">
          {step.percent_right}% of those who took it got this step right
        </p>
      )}
    </div>
  );
}
