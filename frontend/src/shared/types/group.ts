export interface GroupCategory {
  id: string;
  name: string;
  color: string | null;
  description: string;
  is_default: boolean;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface GroupListResponse {
  items: GroupCategory[];
  total: number;
}

export interface CreateGroupPayload {
  name: string;
  color?: string | null;
  description?: string;
}

export interface UpdateGroupPayload {
  name?: string;
  color?: string | null;
  description?: string;
}

export interface DeleteGroupResponse {
  deleted_id: string;
  deleted_name: string;
  reassigned_documents: number;
  fallback_group: string;
}

export const GROUP_COLOR_PRESETS: ReadonlyArray<{ hex: string; label: string }> = [
  { hex: "#3b82f6", label: "Blue" },
  { hex: "#10b981", label: "Emerald" },
  { hex: "#8b5cf6", label: "Violet" },
  { hex: "#f59e0b", label: "Amber" },
  { hex: "#ec4899", label: "Pink" },
  { hex: "#06b6d4", label: "Cyan" },
  { hex: "#ef4444", label: "Red" },
  { hex: "#64748b", label: "Slate" },
];
