import "katex/dist/katex.min.css";

import katex from "katex";
import { Fragment } from "react";

/** Text with LaTeX formulas between dollar signs, such as "Compute $5!$", and **bold** words. */
export function MathText({ children }: { children: string }) {
  // Each match is a formula with the punctuation after it, or the text up to the next one.
  const parts = children.matchAll(/\$+([^$]+)\$+([.,:;?!)]*)|[^$]+|\$/g);

  return [...parts].map(([text, formula, punctuation], index) =>
    formula ? (
      // Keeps the punctuation from moving to the next line by itself.
      <span key={index} className="whitespace-nowrap">
        <Formula
          latex={formula}
          className="inline-block max-w-full overflow-x-auto overflow-y-hidden align-middle whitespace-normal"
        />
        {punctuation}
      </span>
    ) : (
      <Fragment key={index}>{withBold(text)}</Fragment>
    ),
  );
}

export function Formula({
  latex,
  isDisplay = false,
  className = "",
}: {
  latex: string;
  isDisplay?: boolean;
  className?: string;
}) {
  return (
    <span
      // Formulas read from left to right, even inside Hebrew.
      dir="ltr"
      className={className}
      // KaTeX escapes its input, and shows a formula it can't read as plain text.
      dangerouslySetInnerHTML={{
        __html: katex.renderToString(latex, {
          displayMode: isDisplay,
          throwOnError: false,
          strict: "ignore",
        }),
      }}
    />
  );
}

function withBold(text: string) {
  // Splitting on a captured group puts the bold parts at the odd places.
  return text
    .split(/\*\*(.+?)\*\*/g)
    .map((part, index) => (index % 2 ? <strong key={index}>{part}</strong> : part));
}
