import type { FormEvent } from "react";

import { Button } from "../../components/Button";
import { FIELD_STYLE } from "../../components/fieldStyle";
import type { CourseInput } from "./queries";

interface CourseFormProps {
  initial?: CourseInput;
  submitLabel: string;
  isPending: boolean;
  onSubmit: (course: CourseInput) => void;
}

export function CourseForm({ initial, submitLabel, isPending, onSubmit }: CourseFormProps) {
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onSubmit({
      title: String(form.get("title")),
      language: form.get("language") as CourseInput["language"],
      instructions: String(form.get("instructions")),
    });
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Course name
        <input
          name="title"
          required
          // Rejects names made only of spaces, as the server does.
          pattern=".*\S.*"
          maxLength={100}
          dir="auto"
          defaultValue={initial?.title}
          placeholder="Linear Algebra 1"
          className={FIELD_STYLE}
        />
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Language of the material
        <select name="language" defaultValue={initial?.language ?? "en"} className={FIELD_STYLE}>
          <option value="en">English</option>
          <option value="he">Hebrew</option>
        </select>
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Instructions for the AI (optional)
        <textarea
          name="instructions"
          rows={3}
          maxLength={1000}
          dir="auto"
          defaultValue={initial?.instructions}
          placeholder="The exam focuses on proofs"
          className={`py-2 ${FIELD_STYLE}`}
        />
      </label>
      <Button type="submit" disabled={isPending}>
        {submitLabel}
      </Button>
    </form>
  );
}
