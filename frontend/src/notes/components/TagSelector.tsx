import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from "react";

import { findCanonicalMatch, normalizeTagName } from "../utils/metadataHelpers";

export interface TagSelectorHandle {
  flushPendingTag: () => string[] | null;
}

interface TagSelectorProps {
  selectedTags: string[];
  availableTags: string[];
  disabled?: boolean;
  onChange: (nextTags: string[]) => void;
  onCreateTag?: (newTag: string) => void;
}

type TagOption =
  | { kind: "existing"; value: string }
  | { kind: "create"; value: string };

export const TagSelector = forwardRef<TagSelectorHandle, TagSelectorProps>(
  function TagSelector(
    { selectedTags, availableTags, disabled = false, onChange, onCreateTag },
    ref,
  ) {
    const [query, setQuery] = useState<string>("");
    const [isOpen, setIsOpen] = useState<boolean>(false);
    const [isFocused, setIsFocused] = useState<boolean>(false);
    const [activeIndex, setActiveIndex] = useState<number>(0);

    const containerRef = useRef<HTMLDivElement | null>(null);
    const inputRef = useRef<HTMLInputElement | null>(null);

    useEffect(() => {
      if (disabled) {
        setIsOpen(false);
      }
    }, [disabled]);

    const selectedLowerSet = useMemo(
      () => new Set(selectedTags.map((tag) => tag.toLowerCase())),
      [selectedTags],
    );

    const normalizedQuery = normalizeTagName(query);
    const queryLower = normalizedQuery.toLowerCase();

    const options = useMemo<TagOption[]>(() => {
      const filtered = availableTags.filter((tag) => {
        const lower = tag.toLowerCase();
        if (selectedLowerSet.has(lower)) {
          return false;
        }
        if (!queryLower) {
          return true;
        }
        return lower.includes(queryLower);
      });

      if (queryLower) {
        const exactIdx = filtered.findIndex((tag) => tag.toLowerCase() === queryLower);
        if (exactIdx > 0) {
          const [exact] = filtered.splice(exactIdx, 1);
          filtered.unshift(exact);
        }
      }

      const result: TagOption[] = filtered.map((tag) => ({
        kind: "existing",
        value: tag,
      }));

      const canCreate =
        normalizedQuery.length > 0 &&
        !selectedLowerSet.has(queryLower) &&
        !findCanonicalMatch(availableTags, normalizedQuery);

      if (canCreate) {
        result.push({ kind: "create", value: normalizedQuery });
      }

      return result;
    }, [availableTags, normalizedQuery, queryLower, selectedLowerSet]);

    const clampedActiveIndex =
      options.length === 0 ? -1 : Math.min(Math.max(activeIndex, 0), options.length - 1);

    const commitRawTags = (rawTokens: readonly string[]): string[] | null => {
      let nextSelected = selectedTags;
      let changed = false;

      for (const raw of rawTokens) {
        const normalized = normalizeTagName(raw);
        if (!normalized) {
          continue;
        }
        const lower = normalized.toLowerCase();
        if (nextSelected.some((tag) => tag.toLowerCase() === lower)) {
          continue;
        }

        const canonicalExisting = findCanonicalMatch(availableTags, normalized);
        if (canonicalExisting) {
          nextSelected = [...nextSelected, canonicalExisting];
          changed = true;
        } else {
          onCreateTag?.(normalized);
          nextSelected = [...nextSelected, normalized];
          changed = true;
        }
      }

      if (changed) {
        onChange(nextSelected);
        return nextSelected;
      }
      return null;
    };

    useImperativeHandle(
      ref,
      () => ({
        flushPendingTag: () => {
          const pending = query.trim();
          if (!pending) {
            return null;
          }
          const tokens = pending.includes(",") ? pending.split(",") : [pending];
          const updated = commitRawTags(tokens);
          setQuery("");
          setActiveIndex(0);
          setIsOpen(false);
          return updated;
        },
      }),
      [availableTags, onChange, onCreateTag, query, selectedTags],
    );

    const handleSelectOption = (option: TagOption) => {
      if (disabled) {
        return;
      }
      const lower = option.value.toLowerCase();
      if (!selectedLowerSet.has(lower)) {
        if (option.kind === "create") {
          onCreateTag?.(option.value);
        }
        onChange([...selectedTags, option.value]);
      }
      setQuery("");
      setActiveIndex(0);
      setIsOpen(true);
      inputRef.current?.focus();
    };

    const handleRemoveTag = (tagToRemove: string) => {
      if (disabled) {
        return;
      }
      onChange(selectedTags.filter((tag) => tag !== tagToRemove));
      inputRef.current?.focus();
    };

    const handleInputChange = (event: React.ChangeEvent<HTMLInputElement>) => {
      const nextValue = event.target.value;
      if (nextValue.includes(",")) {
        const parts = nextValue.split(",");
        const trailing = parts.pop() ?? "";
        commitRawTags(parts);
        setQuery(trailing);
        setActiveIndex(0);
        setIsOpen(true);
        return;
      }
      setQuery(nextValue);
      setActiveIndex(0);
      setIsOpen(true);
    };

    const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
      if (disabled) {
        return;
      }

      if (event.key === "ArrowDown") {
        event.preventDefault();
        if (!isOpen) {
          setIsOpen(true);
          setActiveIndex(0);
        } else if (options.length > 0) {
          setActiveIndex((prev) => (prev + 1) % options.length);
        }
        return;
      }

      if (event.key === "ArrowUp") {
        event.preventDefault();
        if (!isOpen) {
          setIsOpen(true);
          setActiveIndex(Math.max(options.length - 1, 0));
        } else if (options.length > 0) {
          setActiveIndex((prev) => (prev - 1 + options.length) % options.length);
        }
        return;
      }

      if (event.key === ",") {
        event.preventDefault();
        if (normalizedQuery.length > 0) {
          commitRawTags([query]);
        }
        setQuery("");
        setActiveIndex(0);
        setIsOpen(true);
        return;
      }

      if (event.key === "Enter") {
        event.preventDefault();
        if (isOpen && clampedActiveIndex >= 0 && options[clampedActiveIndex]) {
          handleSelectOption(options[clampedActiveIndex]);
          return;
        }
        if (normalizedQuery.length > 0) {
          commitRawTags([query]);
          setQuery("");
          setActiveIndex(0);
        }
        return;
      }

      if (event.key === "Backspace" && query.length === 0 && selectedTags.length > 0) {
        event.preventDefault();
        onChange(selectedTags.slice(0, -1));
        return;
      }

      if (event.key === "Escape") {
        event.preventDefault();
        setIsOpen(false);
      }
    };

    const handleContainerBlur = (event: React.FocusEvent<HTMLDivElement>) => {
      const nextTarget = event.relatedTarget as Node | null;
      if (containerRef.current && nextTarget && containerRef.current.contains(nextTarget)) {
        return;
      }
      if (normalizedQuery.length > 0) {
        commitRawTags([query]);
      }
      setQuery("");
      setIsFocused(false);
      setIsOpen(false);
    };

    const handleBoxClick = () => {
      if (disabled) {
        return;
      }
      inputRef.current?.focus();
      setIsOpen(true);
    };

    return (
      <div
        ref={containerRef}
        className={`tag-selector ${isFocused ? "tag-selector-focused" : ""} ${
          disabled ? "tag-selector-disabled" : ""
        }`}
        onClick={handleBoxClick}
        onBlur={handleContainerBlur}
      >
        {selectedTags.map((tag) => (
          <span key={tag} className="tag-badge">
            <span className="tag-badge-label">#{tag}</span>
            <button
              type="button"
              className="tag-badge-remove"
              disabled={disabled}
              aria-label={`Remove tag ${tag}`}
              onMouseDown={(event) => event.preventDefault()}
              onClick={(event) => {
                event.stopPropagation();
                handleRemoveTag(tag);
              }}
            >
              ×
            </button>
          </span>
        ))}

        <input
          ref={inputRef}
          type="text"
          className="tag-selector-input"
          role="combobox"
          aria-label="Add or select tags"
          aria-expanded={isOpen}
          aria-autocomplete="list"
          placeholder={selectedTags.length === 0 ? "Select or type a tag..." : "Add tag..."}
          disabled={disabled}
          value={query}
          onFocus={() => {
            setIsFocused(true);
            setIsOpen(true);
          }}
          onChange={handleInputChange}
          onKeyDown={handleKeyDown}
        />

        {isOpen && !disabled && (
          <div className="combobox-popover" role="listbox" aria-label="Available tags">
            {options.length > 0 ? (
              <div className="combobox-list">
                {options.map((option, index) => {
                  const isActive = index === clampedActiveIndex;
                  const isCreate = option.kind === "create";
                  return (
                    <button
                      key={`${option.kind}:${option.value}`}
                      type="button"
                      role="option"
                      aria-selected={isActive}
                      className={`combobox-option ${isActive ? "combobox-option-active" : ""} ${
                        isCreate ? "combobox-option-create" : ""
                      }`}
                      onMouseEnter={() => setActiveIndex(index)}
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={(event) => {
                        event.stopPropagation();
                        handleSelectOption(option);
                      }}
                    >
                      {isCreate ? `+ Create tag "${option.value}"` : `#${option.value}`}
                    </button>
                  );
                })}
              </div>
            ) : (
              <div className="combobox-empty">
                {normalizedQuery.length > 0
                  ? `"#${normalizedQuery}" is already added.`
                  : "Type to create a new tag."}
              </div>
            )}
          </div>
        )}
      </div>
    );
  },
);
