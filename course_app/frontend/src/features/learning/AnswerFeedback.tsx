import { Button } from "../../components/Button";
import { ErrorMessage } from "../../components/ErrorMessage";
import { MathText } from "../../components/MathText";
import { RichText } from "../../components/RichText";
import type { AnswerResult } from "./queries";

interface AnswerFeedbackProps {
  result: AnswerResult;
  isHebrew: boolean;
  /** The learner said their typed answer was right, so it counts as right. */
  isClaimed: boolean;
  claimFailed: boolean;
  /** Missing while the claim is being sent. */
  onClaim?: () => void;
  onContinue: () => void;
}

export function AnswerFeedback({
  result,
  isHebrew,
  isClaimed,
  claimFailed,
  onClaim,
  onContinue,
}: AnswerFeedbackProps) {
  const { is_correct, is_misspelled, correct_response, explanation, sources } = result;
  const isTyped = correct_response.type === "fill_blank";
  const direction = isHebrew ? "rtl" : "ltr";

  return (
    <footer
      role="status"
      className={`explanation flex animate-slide-up max-h-[60dvh] flex-col gap-3 rounded-t-2xl p-5 ${is_correct ? "bg-correct-soft text-correct-text" : "bg-primary-soft"}`}
    >
      <div className="flex flex-col gap-3 overflow-y-auto">
        <p className="font-heading text-xl font-bold">
          {is_correct ? "Correct!" : "Not quite"}
          {correct_response.type === "fill_blank" && (!is_correct || is_misspelled) && (
            <>
              {is_correct ? " Spelling: " : ". Answer: "}
              <bdi>
                <MathText>{asFormula(correct_response.text)}</MathText>
              </bdi>
            </>
          )}
        </p>
        {isClaimed && (
          <p className="text-sm font-semibold">
            Counted as right. The course owner will check this answer.
          </p>
        )}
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
      {!is_correct && !isClaimed && (
        <>
          {claimFailed && <ErrorMessage>Couldn't send it. Try again.</ErrorMessage>}
          {isTyped && (
            <Button variant="secondary" disabled={!onClaim} onClick={onClaim}>
              My answer was right
            </Button>
          )}
          <p className="text-center text-xs">This exercise comes back at the end of the lesson</p>
        </>
      )}
    </footer>
  );
}

/** Some accepted answers are LaTeX without the dollar signs. */
export function asFormula(text: string): string {
  return text.includes("\\") && !text.includes("$") ? `$${text}$` : text;
}
