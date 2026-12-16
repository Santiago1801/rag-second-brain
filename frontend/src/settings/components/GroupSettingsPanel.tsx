import { useState } from "react";

import {
  GROUP_COLOR_PRESETS,
  type CreateGroupPayload,
  type GroupCategory,
  type UpdateGroupPayload,
} from "../../shared/types/group";

export interface GroupSettingsPanelProps {
  groups: GroupCategory[];
  isLoading: boolean;
  isCreating: boolean;
  updatingId: string | null;
  deletingId: string | null;
  error: string | null;
  successMessage: string | null;
  onCreate: (payload: CreateGroupPayload) => Promise<boolean>;
  onUpdate: (groupId: string, payload: UpdateGroupPayload) => Promise<boolean>;
  onDelete: (groupId: string) => Promise<boolean>;
}

const DEFAULT_NEW_COLOR = GROUP_COLOR_PRESETS[0].hex;

function formatDocCount(count: number): string {
  return count === 1 ? "1 note" : `${count} notes`;
}

export function GroupSettingsPanel({
  groups,
  isLoading,
  isCreating,
  updatingId,
  deletingId,
  error,
  successMessage,
  onCreate,
  onUpdate,
  onDelete,
}: GroupSettingsPanelProps) {
  const [newName, setNewName] = useState<string>("");
  const [newColor, setNewColor] = useState<string | null>(DEFAULT_NEW_COLOR);
  const [newDescription, setNewDescription] = useState<string>("");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState<string>("");
  const [editColor, setEditColor] = useState<string | null>(null);
  const [editDescription, setEditDescription] = useState<string>("");

  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const isBusy = isCreating || updatingId !== null || deletingId !== null;

  const handleCreateSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmedName = newName.trim();
    if (!trimmedName || isBusy) {
      return;
    }

    const ok = await onCreate({
      name: trimmedName,
      color: newColor,
      description: newDescription.trim(),
    });
    if (ok) {
      setNewName("");
      setNewDescription("");
      setNewColor(DEFAULT_NEW_COLOR);
    }
  };

  const startEditing = (group: GroupCategory) => {
    setConfirmDeleteId(null);
    setEditingId(group.id);
    setEditName(group.name);
    setEditColor(group.color);
    setEditDescription(group.description);
  };

  const cancelEditing = () => {
    setEditingId(null);
    setEditName("");
    setEditColor(null);
    setEditDescription("");
  };

  const handleSaveEdit = async (group: GroupCategory) => {
    const trimmedName = editName.trim();
    if (!group.is_default && !trimmedName) {
      return;
    }
    const payload: UpdateGroupPayload = {
      color: editColor,
      description: editDescription.trim(),
    };
    if (!group.is_default) {
      payload.name = trimmedName;
    }

    const ok = await onUpdate(group.id, payload);
    if (ok) {
      cancelEditing();
    }
  };

  const handleConfirmDelete = async (groupId: string) => {
    const ok = await onDelete(groupId);
    if (ok) {
      setConfirmDeleteId(null);
    }
  };

  return (
    <section id="settings-categories" className="panel settings-section">
      <header className="panel-header">
        <div>
          <h2>Categories &amp; Groups</h2>
          <p className="muted">
            Define focused knowledge categories here. Notes, document imports, RAG Chat, Learning
            Mode, Knowledge Graph colors, and portable <code>.zip</code> backups all stay in sync
            with this catalog.
          </p>
        </div>
        <span className="badge badge-neutral">
          {groups.length} {groups.length === 1 ? "CATEGORY" : "CATEGORIES"}
        </span>
      </header>

      {error ? (
        <div className="alert alert-error" role="alert">
          <strong>Category error:</strong> {error}
        </div>
      ) : null}

      {successMessage ? (
        <div className="alert alert-ok" role="status">
          {successMessage}
        </div>
      ) : null}

      <div className="group-settings-grid">
        <article className="card">
          <div className="card-header">
            <h3>Add Category</h3>
            <span className="badge badge-ok">POSTGRESQL</span>
          </div>

          <form className="form-stack" onSubmit={(event) => void handleCreateSubmit(event)}>
            <label className="field-group">
              <span className="field-label">Category Name</span>
              <input
                type="text"
                className="text-input"
                value={newName}
                maxLength={120}
                placeholder="e.g. Programming, Architecture, Study"
                onChange={(event) => setNewName(event.target.value)}
                disabled={isBusy}
                required
              />
            </label>

            <div className="field-group">
              <span className="field-label">Color (optional — used in Notes &amp; Graph)</span>
              <div className="color-picker-row">
                {GROUP_COLOR_PRESETS.map((preset) => {
                  const isSelected = newColor?.toLowerCase() === preset.hex;
                  return (
                    <button
                      key={preset.hex}
                      type="button"
                      className={`color-swatch ${isSelected ? "color-swatch-active" : ""}`}
                      style={{ backgroundColor: preset.hex }}
                      title={preset.label}
                      aria-label={`Select ${preset.label} color`}
                      aria-pressed={isSelected}
                      disabled={isBusy}
                      onClick={() => setNewColor(preset.hex)}
                    />
                  );
                })}
                <label className="color-custom-input" title="Pick custom color">
                  <input
                    type="color"
                    value={newColor ?? DEFAULT_NEW_COLOR}
                    aria-label="Custom category color"
                    disabled={isBusy}
                    onChange={(event) => setNewColor(event.target.value)}
                  />
                </label>
                <button
                  type="button"
                  className={`btn-xs ${newColor === null ? "btn-primary" : "btn-secondary"}`}
                  disabled={isBusy}
                  onClick={() => setNewColor(null)}
                >
                  Auto
                </button>
              </div>
            </div>

            <label className="field-group">
              <span className="field-label">Description (optional)</span>
              <input
                type="text"
                className="text-input"
                value={newDescription}
                maxLength={300}
                placeholder="Short scope for what belongs in this category..."
                onChange={(event) => setNewDescription(event.target.value)}
                disabled={isBusy}
              />
            </label>

            <div className="settings-actions">
              <button
                type="submit"
                className="btn-primary"
                disabled={isBusy || newName.trim().length === 0}
              >
                {isCreating ? "Adding..." : "Add Category"}
              </button>
            </div>
          </form>
        </article>

        <article className="card">
          <div className="card-header">
            <h3>Configured Categories</h3>
            <span className="muted group-settings-subnote">Strict catalog mode</span>
          </div>

          {isLoading ? (
            <p className="muted">Loading categories...</p>
          ) : groups.length === 0 ? (
            <p className="muted">No categories configured yet.</p>
          ) : (
            <ul className="group-catalog-list">
              {groups.map((group) => {
                const isEditing = editingId === group.id;
                const isConfirmingDelete = confirmDeleteId === group.id;
                const isUpdatingThis = updatingId === group.id;
                const isDeletingThis = deletingId === group.id;

                if (isEditing) {
                  return (
                    <li key={group.id} className="group-catalog-item group-catalog-item-editing">
                      <div className="form-stack">
                        <label className="field-group">
                          <span className="field-label">
                            Name {group.is_default ? "(protected default)" : ""}
                          </span>
                          <input
                            type="text"
                            className="text-input"
                            value={editName}
                            maxLength={120}
                            disabled={group.is_default || isUpdatingThis}
                            onChange={(event) => setEditName(event.target.value)}
                          />
                        </label>

                        <div className="field-group">
                          <span className="field-label">Color</span>
                          <div className="color-picker-row">
                            {GROUP_COLOR_PRESETS.map((preset) => {
                              const isSelected = editColor?.toLowerCase() === preset.hex;
                              return (
                                <button
                                  key={preset.hex}
                                  type="button"
                                  className={`color-swatch ${isSelected ? "color-swatch-active" : ""}`}
                                  style={{ backgroundColor: preset.hex }}
                                  title={preset.label}
                                  aria-label={`Select ${preset.label} color`}
                                  disabled={isUpdatingThis}
                                  onClick={() => setEditColor(preset.hex)}
                                />
                              );
                            })}
                            <label className="color-custom-input" title="Pick custom color">
                              <input
                                type="color"
                                value={editColor ?? DEFAULT_NEW_COLOR}
                                aria-label="Custom category color"
                                disabled={isUpdatingThis}
                                onChange={(event) => setEditColor(event.target.value)}
                              />
                            </label>
                            <button
                              type="button"
                              className={`btn-xs ${editColor === null ? "btn-primary" : "btn-secondary"}`}
                              disabled={isUpdatingThis}
                              onClick={() => setEditColor(null)}
                            >
                              Auto
                            </button>
                          </div>
                        </div>

                        <label className="field-group">
                          <span className="field-label">Description</span>
                          <input
                            type="text"
                            className="text-input"
                            value={editDescription}
                            maxLength={300}
                            placeholder="Optional description..."
                            disabled={isUpdatingThis}
                            onChange={(event) => setEditDescription(event.target.value)}
                          />
                        </label>

                        <div className="group-catalog-edit-actions">
                          <button
                            type="button"
                            className="btn-primary btn-compact"
                            disabled={
                              isUpdatingThis || (!group.is_default && editName.trim().length === 0)
                            }
                            onClick={() => void handleSaveEdit(group)}
                          >
                            {isUpdatingThis ? "Saving..." : "Save"}
                          </button>
                          <button
                            type="button"
                            className="btn-secondary btn-compact"
                            disabled={isUpdatingThis}
                            onClick={cancelEditing}
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    </li>
                  );
                }

                return (
                  <li key={group.id} className="group-catalog-item">
                    <div className="group-catalog-main">
                      <span
                        className="group-color-dot"
                        style={{ backgroundColor: group.color ?? "#64748b" }}
                        aria-hidden="true"
                      />
                      <div className="group-catalog-info">
                        <div className="group-catalog-title-row">
                          <strong className="group-catalog-name">{group.name}</strong>
                          {group.is_default ? (
                            <span className="badge badge-neutral">DEFAULT</span>
                          ) : null}
                          <span className="group-doc-count">
                            {formatDocCount(group.document_count)}
                          </span>
                        </div>
                        {group.description ? (
                          <p className="muted group-catalog-desc">{group.description}</p>
                        ) : null}
                      </div>
                    </div>

                    <div className="group-catalog-actions">
                      <button
                        type="button"
                        className="btn-secondary btn-xs"
                        disabled={isBusy}
                        onClick={() => startEditing(group)}
                      >
                        Edit
                      </button>
                      {!group.is_default ? (
                        <button
                          type="button"
                          className="btn-danger-outline btn-xs"
                          disabled={isBusy}
                          onClick={() => {
                            setEditingId(null);
                            setConfirmDeleteId(
                              isConfirmingDelete ? null : group.id,
                            );
                          }}
                        >
                          Delete
                        </button>
                      ) : null}
                    </div>

                    {isConfirmingDelete ? (
                      <div className="group-delete-confirm" role="alert">
                        <span>
                          Delete <strong>{group.name}</strong>?{" "}
                          {group.document_count > 0
                            ? `${formatDocCount(group.document_count)} will be moved to General.`
                            : "No notes are currently assigned to this category."}
                        </span>
                        <div className="group-delete-confirm-actions">
                          <button
                            type="button"
                            className="btn-danger btn-xs"
                            disabled={isDeletingThis}
                            onClick={() => void handleConfirmDelete(group.id)}
                          >
                            {isDeletingThis ? "Deleting..." : "Confirm Delete"}
                          </button>
                          <button
                            type="button"
                            className="btn-secondary btn-xs"
                            disabled={isDeletingThis}
                            onClick={() => setConfirmDeleteId(null)}
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </article>
      </div>
    </section>
  );
}
