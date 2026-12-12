import { type FormEvent, useState } from "react";

import { Button } from "../../components/Button";
import { FIELD_STYLE } from "../../components/fieldStyle";
import { Select } from "../../components/Select";
import type { CourseInput } from "./queries";

const LANGUAGES: { value: CourseInput["language"]; label: string }[] = [
  { value: "en", label: "English" },
  { value: "he", label: "Hebrew" },
];

interface CourseFormProps {
  initial?: CourseInput;
  submitLabel: string;
  isPending: boolean;
  onSubmit: (course: CourseInput) => void;
}

export function CourseForm({ initial, submitLabel, isPending, onSubmit }: CourseFormProps) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [language, setLanguage] = useState(initial?.language ?? "en");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onSubmit({
      title,
      language,
      instructions: String(form.get("instructions")),
    });
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Course name
        <input
          maxLength={100}
          dir="auto"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="Linear Algebra 1"
          className={FIELD_STYLE}
        />
      </label>
      <div className="flex flex-col gap-1.5 text-sm font-semibold">
        Language of the material
        <Select
          label="Language of the material"
          value={language}
          options={LANGUAGES}
          onChange={setLanguage}
        />
      </div>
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
      <Button type="submit" disabled={isPending || !title.trim()}>
        {submitLabel}
      </Button>
    </form>
  );
}
