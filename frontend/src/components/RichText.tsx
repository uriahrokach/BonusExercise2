import { Formula, MathText } from "./MathText";

type Block =
  | { kind: "paragraph"; text: string }
  | { kind: "formula"; latex: string }
  | { kind: "list"; items: string[] };

/** A longer text, such as an explanation: lines, "- " lists, and "$$…$$" formulas. */
export function RichText({ children }: { children: string }) {
  return (
    <div className="flex flex-col gap-2.5">
      {toBlocks(children).map((block, index) => {
        if (block.kind === "formula") {
          return (
            <div key={index} className="overflow-x-auto overflow-y-hidden">
              <Formula latex={block.latex} isDisplay />
            </div>
          );
        }
        if (block.kind === "list") {
          return (
            <ul key={index} className="flex list-disc flex-col gap-1.5 ps-5">
              {block.items.map((item, itemIndex) => (
                <li key={itemIndex}>
                  <MathText>{item}</MathText>
                </li>
              ))}
            </ul>
          );
        }
        return (
          <p key={index}>
            <MathText>{block.text}</MathText>
          </p>
        );
      })}
    </div>
  );
}

function toBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  for (const line of text.split("\n").map((item) => item.trim())) {
    const [, latex] = line.match(/^\$\$(.+)\$\$$/) ?? [];
    const [, item] = line.match(/^[-•*] (.*)$/) ?? [];
    const last = blocks.at(-1);
    if (!line) continue;
    if (latex) blocks.push({ kind: "formula", latex });
    else if (item && last?.kind === "list") last.items.push(item);
    else if (item) blocks.push({ kind: "list", items: [item] });
    else blocks.push({ kind: "paragraph", text: line });
  }
  return blocks;
}
