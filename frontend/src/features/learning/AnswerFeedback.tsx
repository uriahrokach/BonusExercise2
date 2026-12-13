import { Button } from "../../components/Button";
import { MathText } from "../../components/MathText";
import { RichText } from "../../components/RichText";
import type { AnswerResult } from "./queries";

interface AnswerFeedbackProps {
  result: AnswerResult;
  isHebrew: boolean;
  onContinue: () => void;
}

export function AnswerFeedback({ result, isHebrew, onContinue }: AnswerFeedbackProps) {
  const { is_correct, correct_response, explanation, sources } = result;
  const direction = isHebrew ? "rtl" : "ltr";

  return (
    <footer
      role="status"
      className={`explanation flex animate-slide-up max-h-[60dvh] flex-col gap-3 rounded-t-2xl p-5 ${is_correct ? "bg-correct-soft text-correct-text" : "bg-primary-soft"}`}
    >
      <div className="flex flex-col gap-3 overflow-y-auto">
        <p className="font-heading text-xl font-bold">
          {is_correct ? "Correct!" : "Not quite"}
          {!is_correct && correct_response.type === "fill_blank" && (
            <>
              . Answer: <bdi><MathText>{asFormula(correct_response.text)}</MathText></bdi>
            </>
          )}
        </p>
        <div dir={direction} className="text-sm leading-relaxed">
          <RichText>{explanation}</RichText>
        </div>
        {!is_correct &&
          sources.map((source, index) => (
            <details key={index} className="rounded-xl bg-surface px-3 text-sm">
              <summary className="min-h-11 content-center font-semibold">
                <bdi>{source.filename}</bdi>
                {source.page && `, page ${source.page}`}
              </summary>
              <p dir={direction} className="pb-3 text-muted whitespace-pre-line">
                {source.text}
              </p>
            </details>
          ))}
      </div>
      <Button className={is_correct ? "bg-correct" : ""} onClick={onContinue}>
        Continue
      </Button>
      {!is_correct && (
        <p className="text-center text-xs">This exercise comes back at the end of the lesson</p>
      )}
    </footer>
  );
}

/** Some accepted answers are LaTeX without the dollar signs. */
function asFormula(text: string): string {
  return text.includes("\\") && !text.includes("$") ? `$${text}$` : text;
}
