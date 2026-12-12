export function PlaceholderPage({ title }: { title: string }) {
  return (
    <>
      <h1 className="font-heading text-2xl font-bold">{title}</h1>
      <p className="mt-2 text-sm text-muted">Nothing here yet.</p>
    </>
  );
}
