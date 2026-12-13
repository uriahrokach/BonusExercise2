import { useState } from "react";

import { FIELD_STYLE } from "./fieldStyle";
import { Sheet } from "./Sheet";

interface SelectProps<Value> {
  label: string;
  value: Value;
  options: { value: Value; label: string }[];
  onChange: (value: Value) => void;
  disabled?: boolean;
}

/** A choice from a list, which opens in a sheet. */
export function Select<Value extends string | number>({
  label,
  value,
  options,
  onChange,
  disabled,
}: SelectProps<Value>) {
  const [isOpen, setIsOpen] = useState(false);
  const selected = options.find((option) => option.value === value);

  return (
    <>
      <button
        type="button"
        aria-haspopup="dialog"
        aria-label={`${label}: ${selected?.label}`}
        disabled={disabled}
        onClick={() => setIsOpen(true)}
        className={`flex items-center justify-between gap-2 disabled:opacity-60 ${FIELD_STYLE}`}
      >
        {selected?.label}
        <svg
          className="size-3.5 shrink-0 text-muted"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>
      {isOpen && (
        <Sheet title={label} onClose={() => setIsOpen(false)}>
          {(close) => (
            <ul className="flex flex-col gap-2">
              {options.map((option) => (
                <li key={option.value}>
                  <button
                    type="button"
                    aria-pressed={option.value === value}
                    onClick={() => {
                      onChange(option.value);
                      void close();
                    }}
                    className={`min-h-11 w-full rounded-xl border-2 px-3 text-start text-sm font-medium ${option.value === value ? "border-ink bg-background" : "border-border"}`}
                  >
                    {option.label}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Sheet>
      )}
    </>
  );
}
