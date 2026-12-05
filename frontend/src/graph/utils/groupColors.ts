const GROUP_COLOR_PALETTE: ReadonlyArray<string> = [
  "#4c9aff",
  "#56d39a",
  "#f2a65a",
  "#c084fc",
  "#f472b6",
  "#38bdf8",
  "#facc15",
  "#fb7185",
  "#2dd4bf",
  "#a78bfa",
];

function hashString(input: string): number {
  let hash = 2166136261;
  for (let idx = 0; idx < input.length; idx += 1) {
    hash ^= input.charCodeAt(idx);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

export function getGroupColor(groupName: string): string {
  const normalized = groupName.trim().toLowerCase() || "general";
  const index = hashString(normalized) % GROUP_COLOR_PALETTE.length;
  return GROUP_COLOR_PALETTE[index] ?? "#4c9aff";
}

export function buildGroupColorEntries(
  groups: ReadonlyArray<string>,
): Array<{ group: string; color: string }> {
  return groups.map((group) => ({
    group,
    color: getGroupColor(group),
  }));
}
