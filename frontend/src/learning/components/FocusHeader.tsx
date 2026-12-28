import { Icon } from "../../shared/components/Icon";

interface FocusHeaderProps {
  backLabel: string;
  title: string;
  detail: string;
  onBack: () => void;
}

/** Replaces the global navigation in distraction-free screens. */
export function FocusHeader({ backLabel, title, detail, onBack }: FocusHeaderProps) {
  return (
    <header className="focus-header">
      <button type="button" className="btn-secondary btn-glass" onClick={onBack}>
        <Icon name="back" />
        {backLabel}
      </button>
      <div className="focus-status glass">
        <strong>{title}</strong>
        <span className="muted" aria-live="polite">
          {detail}
        </span>
      </div>
    </header>
  );
}
