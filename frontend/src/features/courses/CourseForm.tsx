import type { FormEvent } from "react";

import { Button } from "../../components/Button";
import type { CourseInput } from "./queries";

interface CourseFormProps {
  initial?: CourseInput;
  submitLabel: string;
  isPending: boolean;
  onSubmit: (course: CourseInput) => void;
}

const FIELD = "min-h-11 rounded-xl border border-border bg-surface px-3 text-base font-normal";

export function CourseForm({ initial, submitLabel, isPending, onSubmit }: CourseFormProps) {
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onSubmit({
      title: String(form.get("title")),
      language: form.get("language") as CourseInput["language"],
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
          className={FIELD}
        />
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Language of the material
        <select name="language" defaultValue={initial?.language ?? "en"} className={FIELD}>
          <option value="en">English</option>
          <option value="he">Hebrew</option>
        </select>
      </label>
      <Button type="submit" disabled={isPending}>
        {submitLabel}
      </Button>
    </form>
  );
}
