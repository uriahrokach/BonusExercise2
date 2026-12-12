/** The outline of a page, for the moment before its content arrives. */
export function LoadingPage() {
  return (
    <div role="status" aria-label="Loading" className="flex animate-pulse flex-col gap-5 p-5">
      <div className="h-24 rounded-2xl bg-border" />
      <div className="h-12 w-2/3 rounded-2xl bg-border" />
      <div className="h-40 rounded-2xl bg-border" />
    </div>
  );
}
