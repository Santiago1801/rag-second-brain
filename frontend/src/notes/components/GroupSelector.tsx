import { useEffect, useMemo, useRef, useState } from "react";

import type { GroupCategory } from "../../shared/types/group";
import { normalizeGroupName } from "../utils/metadataHelpers";

interface GroupSelectorProps {
  value: string;
  availableGroups: ReadonlyArray<string>;
  groupCatalog?: ReadonlyArray<GroupCategory>;
  disabled?: boolean;
  compact?: boolean;
  placeholder?: string;
  ariaLabel?: string;
  onChange: (groupName: string) => void;
  onManageGroups?: () => void;
}

interface ResolvedGroupOption {
  name: string;
  color: string | null;
  description: string;
}

export function GroupSelector({
  value,
  availableGroups,
  groupCatalog = [],
  disabled = false,
  compact = false,
  placeholder = "Select category...",
  ariaLabel = "Select category",
  onChange,
  onManageGroups,
}: GroupSelectorProps) {
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const [search, setSearch] = useState<string>("");
  const [activeIndex, setActiveIndex] = useState<number>(0);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const normalizedSearch = normalizeGroupName(search);
  const searchLower = normalizedSearch.toLowerCase();
  const normalizedValueLower = normalizeGroupName(value).toLowerCase();

  const catalogByLower = useMemo(() => {
    const map = new Map<string, GroupCategory>();
    for (const item of groupCatalog) {
      map.set(item.name.toLowerCase(), item);
    }
    return map;
  }, [groupCatalog]);

  const allOptions = useMemo<ResolvedGroupOption[]>(() => {
    if (groupCatalog.length > 0) {
      return groupCatalog.map((item) => ({
        name: item.name,
        color: item.color,
        description: item.description,
      }));
    }
    return availableGroups.map((name) => ({
      name,
      color: null,
      description: "",
    }));
  }, [availableGroups, groupCatalog]);

  const options = useMemo<ResolvedGroupOption[]>(() => {
    const filtered = allOptions.filter((item) => {
      if (!searchLower) {
        return true;
      }
      return (
        item.name.toLowerCase().includes(searchLower) ||
        item.description.toLowerCase().includes(searchLower)
      );
    });

    if (searchLower) {
      const exactIdx = filtered.findIndex((item) => item.name.toLowerCase() === searchLower);
      if (exactIdx > 0) {
        const [exact] = filtered.splice(exactIdx, 1);
        filtered.unshift(exact);
      }
    }

    return filtered;
  }, [allOptions, searchLower]);

  const clampedActiveIndex =
    options.length === 0 ? -1 : Math.min(Math.max(activeIndex, 0), options.length - 1);

  useEffect(() => {
    if (disabled) {
      setIsOpen(false);
      setSearch("");
    }
  }, [disabled]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    searchInputRef.current?.focus();

    const handleOutsideMouseDown = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
        setSearch("");
      }
    };

    document.addEventListener("mousedown", handleOutsideMouseDown);
    return () => document.removeEventListener("mousedown", handleOutsideMouseDown);
  }, [isOpen]);

  const closePopover = (restoreFocus = false) => {
    setIsOpen(false);
    setSearch("");
    setActiveIndex(0);
    if (restoreFocus) {
      triggerRef.current?.focus();
    }
  };

  const handleToggle = () => {
    if (disabled) {
      return;
    }
    if (isOpen) {
      closePopover();
    } else {
      setSearch("");
      setActiveIndex(0);
      setIsOpen(true);
    }
  };

  const handleSelectOption = (option: ResolvedGroupOption) => {
    onChange(option.name);
    closePopover(true);
  };

  const handleSearchKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (options.length > 0) {
        setActiveIndex((prev) => (prev + 1) % options.length);
      }
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      if (options.length > 0) {
        setActiveIndex((prev) => (prev - 1 + options.length) % options.length);
      }
      return;
    }

    if (event.key === "Enter") {
      event.preventDefault();
      if (clampedActiveIndex >= 0 && options[clampedActiveIndex]) {
        handleSelectOption(options[clampedActiveIndex]);
      }
      return;
    }

    if (event.key === "Escape") {
      event.preventDefault();
      closePopover(true);
    }
  };

  const displayValue = normalizeGroupName(value);
  const selectedColor = catalogByLower.get(normalizedValueLower)?.color ?? null;

  return (
    <div
      ref={containerRef}
      className={`group-selector ${compact ? "group-selector-compact" : ""}`}
    >
      <button
        ref={triggerRef}
        type="button"
        className={`group-selector-trigger ${isOpen ? "group-selector-trigger-open" : ""}`}
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-label={ariaLabel}
        onClick={handleToggle}
      >
        <span className="group-selector-trigger-main">
          {selectedColor ? (
            <span
              className="group-color-dot group-color-dot-sm"
              style={{ backgroundColor: selectedColor }}
              aria-hidden="true"
            />
          ) : null}
          <span
            className={displayValue ? "group-selector-value" : "group-selector-placeholder"}
          >
            {displayValue || placeholder}
          </span>
        </span>
        <span className="group-selector-chevron" aria-hidden="true">
          ▾
        </span>
      </button>

      {isOpen && !disabled && (
        <div className="combobox-popover">
          <input
            ref={searchInputRef}
            type="text"
            className="combobox-search"
            placeholder="Filter categories..."
            aria-label="Filter categories"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setActiveIndex(0);
            }}
            onKeyDown={handleSearchKeyDown}
          />
          <div className="combobox-list" role="listbox" aria-label={ariaLabel}>
            {options.length > 0 ? (
              options.map((option, index) => {
                const isActive = index === clampedActiveIndex;
                const isSelected = option.name.toLowerCase() === normalizedValueLower;
                return (
                  <button
                    key={option.name}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    className={`combobox-option ${isActive ? "combobox-option-active" : ""} ${
                      isSelected ? "combobox-option-selected" : ""
                    }`}
                    onMouseEnter={() => setActiveIndex(index)}
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => handleSelectOption(option)}
                  >
                    <span className="combobox-option-main">
                      <span
                        className="group-color-dot group-color-dot-sm"
                        style={{ backgroundColor: option.color ?? "#64748b" }}
                        aria-hidden="true"
                      />
                      <span className="combobox-option-text">
                        <span>{option.name}</span>
                        {option.description ? (
                          <span className="combobox-option-desc">{option.description}</span>
                        ) : null}
                      </span>
                    </span>
                    {isSelected && (
                      <span className="combobox-check" aria-hidden="true">
                        ✓
                      </span>
                    )}
                  </button>
                );
              })
            ) : (
              <div className="combobox-empty">
                No matching categories. Add new categories in Settings.
              </div>
            )}
          </div>
          {onManageGroups ? (
            <div className="combobox-footer">
              <button
                type="button"
                className="combobox-footer-btn"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => {
                  closePopover();
                  onManageGroups();
                }}
              >
                Manage categories in Settings →
              </button>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
