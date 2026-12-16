import { deleteJson, getJson, postJson, putJson } from "../api/client";
import type {
  CreateGroupPayload,
  DeleteGroupResponse,
  GroupCategory,
  GroupListResponse,
  UpdateGroupPayload,
} from "../types/group";

export function listGroups(signal?: AbortSignal): Promise<GroupListResponse> {
  return getJson<GroupListResponse>("/api/v1/groups", signal);
}

export function createGroup(payload: CreateGroupPayload): Promise<GroupCategory> {
  return postJson<GroupCategory, CreateGroupPayload>("/api/v1/groups", payload);
}

export function updateGroup(
  groupId: string,
  payload: UpdateGroupPayload,
): Promise<GroupCategory> {
  return putJson<GroupCategory, UpdateGroupPayload>(
    `/api/v1/groups/${encodeURIComponent(groupId)}`,
    payload,
  );
}

export function deleteGroup(groupId: string): Promise<DeleteGroupResponse> {
  return deleteJson<DeleteGroupResponse>(`/api/v1/groups/${encodeURIComponent(groupId)}`);
}
