import { type ComponentProps, useState } from "react";

import { ConfirmSheet } from "./ConfirmSheet";

type ConfirmButtonProps = Omit<ComponentProps<"button">, "onClick" | "title"> &
  Pick<ComponentProps<typeof ConfirmSheet>, "title" | "text" | "confirmLabel" | "onConfirm">;

/** A text button that asks before it acts. */
export function ConfirmButton({
  title,
  text,
  confirmLabel,
  onConfirm,
  ...props
}: ConfirmButtonProps) {
  const [isAsking, setIsAsking] = useState(false);

  return (
    <>
      <button
        type="button"
        className="min-h-11 text-sm font-semibold text-primary disabled:opacity-60"
        onClick={() => setIsAsking(true)}
        {...props}
      />
      {isAsking && (
        <ConfirmSheet
          title={title}
          text={text}
          confirmLabel={confirmLabel}
          onConfirm={onConfirm}
          onClose={() => setIsAsking(false)}
        />
      )}
    </>
  );
}
