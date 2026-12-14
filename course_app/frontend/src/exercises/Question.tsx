import { MathText } from "../components/MathText";

export function Question({ children }: { children: string }) {
  return (
    <h1 className="font-heading text-xl leading-snug font-bold">
      <MathText>{children}</MathText>
    </h1>
  );
}
