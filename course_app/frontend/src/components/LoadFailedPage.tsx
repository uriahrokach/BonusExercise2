export function LoadFailedPage() {
  return (
    <main className="mx-auto flex h-dvh max-w-md flex-col justify-center gap-4 p-5">
      <p role="alert">Can't reach the server.</p>
      <button
        type="button"
        onClick={() => window.location.reload()}
        className="min-h-13 rounded-xl bg-primary font-semibold text-surface"
      >
        Try again
      </button>
    </main>
  );
}
