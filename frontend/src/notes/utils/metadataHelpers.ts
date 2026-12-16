export const DEFAULT_GROUP_NAME = "General";

export function normalizeGroupName(raw: string): string {
  return raw.trim().replace(/\s+/g, " ");
}

export function normalizeTagName(raw: string): string {
  return raw.trim().replace(/^#+/, "").trim();
}

export function findCanonicalMatch(
  items: readonly string[],
  candidate: string,
): string | undefined {
  const normalizedTarget = candidate.trim().toLowerCase();
  if (!normalizedTarget) {
    return undefined;
  }
  return items.find((item) => item.trim().toLowerCase() === normalizedTarget);
}

export function dedupeNormalizedTags(tags: readonly string[]): string[] {
  const seen = new Set<string>();
  const result: string[] = [];

  for (const raw of tags) {
    const normalized = normalizeTagName(raw);
    if (!normalized) {
      continue;
    }
    const key = normalized.toLowerCase();
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    result.push(normalized);
  }

  return result;
}

export function mergeGroups(
  backendGroups: readonly string[],
  customGroups: readonly string[],
): string[] {
  const seen = new Set<string>([DEFAULT_GROUP_NAME.toLowerCase()]);
  const others: string[] = [];

  for (const raw of [...backendGroups, ...customGroups]) {
    const normalized = normalizeGroupName(raw);
    if (!normalized) {
      continue;
    }
    const key = normalized.toLowerCase();
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    others.push(normalized);
  }

  others.sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }));
  return [DEFAULT_GROUP_NAME, ...others];
}

export function mergeTags(
  backendTags: readonly string[],
  customTags: readonly string[],
  extraTags: readonly string[] = [],
): string[] {
  const seen = new Set<string>();
  const merged: string[] = [];

  for (const raw of [...backendTags, ...customTags, ...extraTags]) {
    const normalized = normalizeTagName(raw);
    if (!normalized) {
      continue;
    }
    const key = normalized.toLowerCase();
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    merged.push(normalized);
  }

  merged.sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }));
  return merged;
}
