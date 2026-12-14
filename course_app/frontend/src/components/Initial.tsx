export function Initial({ name }: { name: string }) {
  return (
    <span
      aria-hidden="true"
      className="flex size-8 shrink-0 items-center justify-center rounded-full bg-social-soft text-sm font-bold text-social-text"
    >
      {name.slice(0, 1).toUpperCase()}
    </span>
  );
}
