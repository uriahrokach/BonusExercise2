interface ProgressBarProps {
  label: string;
  value: number;
  max: number;
}

export function ProgressBar({ label, value, max }: ProgressBarProps) {
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuenow={value}
      aria-valuemax={max}
      className="h-3.5 flex-1 overflow-hidden rounded-full bg-border"
    >
      <div
        className="h-full rounded-full bg-primary transition-transform duration-500 ease-out"
        // Moved instead of resized, which is smoother.
        style={{ transform: `translateX(${(100 * value) / max - 100}%)` }}
      />
    </div>
  );
}
