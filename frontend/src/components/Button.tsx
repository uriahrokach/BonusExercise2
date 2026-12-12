import type { ComponentProps } from "react";

const STYLES = {
  primary: "bg-primary text-surface",
  secondary: "border border-border bg-surface",
};

type ButtonProps = ComponentProps<"button"> & { variant?: keyof typeof STYLES };

export function Button({ variant = "primary", className = "", ...props }: ButtonProps) {
  return (
    <button
      type="button"
      className={`min-h-11 rounded-xl px-4 text-sm font-semibold disabled:opacity-60 ${STYLES[variant]} ${className}`}
      {...props}
    />
  );
}
