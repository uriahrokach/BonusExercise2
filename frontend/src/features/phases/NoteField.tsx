import { FIELD_STYLE } from "../../components/fieldStyle";

export function NoteField({ initial = "" }: { initial?: string }) {
  return (
    <label className="flex flex-col gap-1.5 text-sm font-semibold">
      Note for the AI (optional)
      <input
        name="note"
        maxLength={500}
        dir="auto"
        defaultValue={initial}
        placeholder="The exam focuses on proofs"
        className={FIELD_STYLE}
      />
    </label>
  );
}
