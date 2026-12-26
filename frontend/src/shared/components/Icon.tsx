export type IconName =
  | "arrow-up"
  | "back"
  | "callout"
  | "check"
  | "checklist"
  | "chevron-right"
  | "close"
  | "code"
  | "code-block"
  | "link"
  | "list"
  | "quote"
  | "table"
  | "trash";

const ICON_PATHS: Readonly<Record<IconName, string>> = {
  "arrow-up": "M12 19V5M6 11l6-6 6 6",
  back: "M15 5l-7 7 7 7",
  callout: "M9 18h6M10 21h4M8 14a6 6 0 1 1 8 0c-.7.6-1 1.2-1 2H9c0-.8-.3-1.4-1-2z",
  check: "M5 13l4 4L19 7",
  checklist: "M4 7l1.5 1.5L8 6M4 16l1.5 1.5L8 15M12 7h8M12 16h8",
  "chevron-right": "M9 5l7 7-7 7",
  close: "M6 6l12 12M18 6L6 18",
  code: "M8 7l-5 5 5 5M16 7l5 5-5 5",
  "code-block": "M4 5h16v14H4zM10 9.5L7.5 12l2.5 2.5M14 9.5l2.5 2.5-2.5 2.5",
  link: "M9 4H5v16h4M15 4h4v16h-4",
  list: "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01",
  quote: "M10 8c-3 0-5 2-5 5v3h5v-4H7M19 8c-3 0-5 2-5 5v3h5v-4h-3",
  table: "M4 5h16v14H4zM4 10h16M12 5v14",
  trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5",
};

interface IconProps {
  name: IconName;
  size?: number;
}

/** Decorative icon: the control that contains it must carry the accessible name. */
export function Icon({ name, size = 18 }: IconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={ICON_PATHS[name]} />
    </svg>
  );
}
