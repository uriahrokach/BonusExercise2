import { Button } from "./Button";
import { Sheet } from "./Sheet";

interface ConfirmSheetProps {
  title: string;
  text: string;
  confirmLabel: string;
  onConfirm: () => void;
  onClose: () => void;
}

export function ConfirmSheet({ title, text, confirmLabel, onConfirm, onClose }: ConfirmSheetProps) {
  return (
    <Sheet title={title} onClose={onClose}>
      {(close) => (
        <>
          <p className="text-sm text-muted">{text}</p>
          <div className="grid grid-cols-2 gap-3">
            <Button variant="secondary" onClick={close}>
              Cancel
            </Button>
            <Button
              onClick={async () => {
                await close();
                onConfirm();
              }}
            >
              {confirmLabel}
            </Button>
          </div>
        </>
      )}
    </Sheet>
  );
}
