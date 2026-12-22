import { Icon } from "./Icon";

interface BannerProps {
  kind: "error" | "success";
  message: string | null;
  onDismiss: () => void;
}

export function Banner({ kind, message, onDismiss }: BannerProps) {
  if (!message) {
    return null;
  }
  return (
    <div
      className={`alert alert-${kind} alert-dismissible`}
      role={kind === "error" ? "alert" : "status"}
    >
      <span>{message}</span>
      <button type="button" className="icon-btn" onClick={onDismiss} aria-label="Dismiss message">
        <Icon name="close" size={16} />
      </button>
    </div>
  );
}
