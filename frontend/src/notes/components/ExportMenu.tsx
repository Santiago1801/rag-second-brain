import { useEffect, useRef, useState } from "react";

import type { ExportFormat } from "../hooks/useNoteExport";

interface ExportMenuProps {
  disabled?: boolean;
  onExport: (format: ExportFormat) => void;
}

const OPTIONS: ReadonlyArray<{ format: ExportFormat; label: string; description: string }> = [
  { format: "markdown", label: "Markdown (.md)", description: "Editable text, as you wrote it" },
  { format: "pdf", label: "PDF or print", description: "Choose “Save as PDF” as the printer" },
];

export function ExportMenu({ disabled = false, onExport }: ExportMenuProps) {
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handleOutsideMouseDown = (event: MouseEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideMouseDown);
    return () => document.removeEventListener("mousedown", handleOutsideMouseDown);
  }, [isOpen]);

  return (
    <div
      ref={containerRef}
      className="export-menu"
      onKeyDown={(event) => {
        if (event.key === "Escape" && isOpen) {
          setIsOpen(false);
          triggerRef.current?.focus();
        }
      }}
    >
      <button
        ref={triggerRef}
        type="button"
        className="link-btn link-btn-neutral"
        disabled={disabled}
        aria-expanded={isOpen}
        title="Download this document"
        onClick={() => setIsOpen((open) => !open)}
      >
        Export
      </button>
      {isOpen && !disabled && (
        <div className="combobox-popover" role="group" aria-label="Export format">
          {OPTIONS.map((option) => (
            <button
              key={option.format}
              type="button"
              className="combobox-option"
              onClick={() => {
                setIsOpen(false);
                onExport(option.format);
              }}
            >
              <span className="combobox-option-text">
                <span>{option.label}</span>
                <span className="combobox-option-desc">{option.description}</span>
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
