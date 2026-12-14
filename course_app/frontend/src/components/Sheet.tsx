import { type ReactNode, useEffect, useId, useRef } from "react";

interface SheetProps {
  title: string;
  /** Called once the sheet has slid out of view. Stop rendering it then. */
  onClose: () => void;
  /** Gets a function that closes the sheet, and is done once it is out of view. */
  children: (close: () => Promise<void>) => ReactNode;
}

/** A panel over the page: at the bottom of a phone, in the middle of a larger screen. */
export function Sheet({ title, onClose, children }: SheetProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  async function waitUntilClosed() {
    const animations = dialog.current?.getAnimations({ subtree: true }) ?? [];
    await Promise.allSettled(animations.map((animation) => animation.finished));
  }

  async function close() {
    dialog.current?.close();
    await waitUntilClosed();
  }

  useEffect(() => dialog.current?.showModal(), []);

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      className="sheet"
      // Also happens when Escape or the phone's back button closes it.
      onClose={() => waitUntilClosed().then(onClose)}
      // The content covers the dialog, so only a click outside it lands on the dialog itself.
      onClick={(event) => event.target === event.currentTarget && close()}
    >
      <div className="flex max-h-[85dvh] flex-col gap-4 overflow-y-auto p-5">
        <div className="flex items-center justify-between gap-3">
          <h2 id={titleId} dir="auto" className="min-w-0 font-heading text-xl font-bold">
            {title}
          </h2>
          <button
            type="button"
            aria-label="Close"
            onClick={close}
            className="-me-3 flex size-11 shrink-0 items-center justify-center text-muted"
          >
            <svg
              className="size-5"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.5"
              aria-hidden="true"
            >
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </div>
        {children(close)}
      </div>
    </dialog>
  );
}
