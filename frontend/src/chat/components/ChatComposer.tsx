import { useState } from "react";

interface ChatComposerProps {
  disabled: boolean;
  onSend: (question: string) => Promise<void>;
}

export function ChatComposer({ disabled, onSend }: ChatComposerProps) {
  const [input, setInput] = useState<string>("");

  const submit = async () => {
    const cleaned = input.trim();
    if (!cleaned || disabled) {
      return;
    }
    setInput("");
    await onSend(cleaned);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submit();
    }
  };

  return (
    <form
      className="chat-composer"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <textarea
        className="chat-composer-input"
        rows={2}
        placeholder="Ask a question over your indexed notes... (Enter to send, Shift+Enter for newline)"
        aria-label="Ask a RAG question"
        value={input}
        disabled={disabled}
        onChange={(event) => setInput(event.target.value)}
        onKeyDown={handleKeyDown}
      />
      <button
        type="submit"
        className="btn-primary chat-send-btn"
        disabled={disabled || input.trim().length === 0}
      >
        {disabled ? "Thinking..." : "Send"}
      </button>
    </form>
  );
}
