import "katex/dist/katex.min.css";

import katex from "katex";
import { Fragment } from "react";

/** Text with LaTeX formulas between dollar signs, such as "Compute $5!$". */
export function MathText({ children }: { children: string }) {
  // Each match is a formula with the punctuation after it, or the text up to the next one.
  const parts = children.matchAll(/\$+([^$]+)\$+([.,:;?!)]*)|[^$]+|\$/g);

  return [...parts].map(([text, formula, punctuation], index) =>
    formula ? (
      // Keeps the punctuation from moving to the next line by itself.
      <span key={index} className="whitespace-nowrap">
        <span
          // Formulas read from left to right, even inside Hebrew.
          dir="ltr"
          className="inline-block max-w-full overflow-x-auto overflow-y-hidden align-middle whitespace-normal"
          // KaTeX escapes its input, and shows a formula it can't read as plain text.
          dangerouslySetInnerHTML={{
            __html: katex.renderToString(formula, { throwOnError: false, strict: "ignore" }),
          }}
        />
        {punctuation}
      </span>
    ) : (
      <Fragment key={index}>{text}</Fragment>
    ),
  );
}
