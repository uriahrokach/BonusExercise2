export function ErrorMessage({ children }: { children: string }) {
  return (
    <p role="alert" className="rounded-xl bg-primary-soft p-4 text-sm text-primary-shadow">
      {children}
    </p>
  );
}
