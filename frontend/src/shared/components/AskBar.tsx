import { useState } from "react";

import { Icon } from "./Icon";

interface AskBarProps {
  label: string;
  placeholder: string;
  isBusy?: boolean;
  onAsk: (question: string) => void;
}

export function AskBar({ label, placeholder, isBusy = false, onAsk }: AskBarProps) {
  const [question, setQuestion] = useState<string>("");

  const submit = () => {
    const cleaned = question.trim();
    if (cleaned.length === 0 || isBusy) {
      return;
    }
    setQuestion("");
    onAsk(cleaned);
  };

  return (
    <form
      className="ask-bar glass"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <textarea
        className="ask-bar-input"
        rows={1}
        placeholder={isBusy ? "Thinking..." : placeholder}
        aria-label={label}
        title="Enter to send, Shift+Enter for a new line"
        value={question}
        disabled={isBusy}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            submit();
          }
        }}
      />
      <button
        type="submit"
        className="ask-bar-send"
        aria-label="Send question"
        disabled={isBusy || question.trim().length === 0}
      >
        <Icon name="arrow-up" size={20} />
      </button>
    </form>
  );
}
