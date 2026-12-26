# Group Categories Settings Panel

Feature: PostgreSQL-backed category (`Group`) catalog managed from Settings, synced across Notes, Chat, Learning, Graph, and Backups, with strict catalog selection in Notes.
Branch: `main` (git ref locking inside `.git/refs/` is blocked by sandbox permissions; commits remain for user execution outside sandbox)

## Specs

- **S1**: "Crea un panel de configuración para poder agregar categorías en la parte de Group que actualmente solo tiene general y me gustaría más enfocado"
- **S2**: "Catálogo en PostgreSQL (nombre + color y descripción opcionales) gestionado en Settings, sincronizado con Notes, Chat, Learning, Graph y backups, permitiendo solo elegir de ese catálogo en Notes (sin creación suelta)"
- **S3**: Maintain Hexagonal Architecture (`domain/` pure Python without framework/infra imports), Alembic revision ID <= 32 chars, `"General"` protected as default fallback (cannot be renamed or deleted; deleting another category reassigns affected notes/chats/decks to `"General"` and updates `.md` frontmatter).
- **S4**: Unit tests covering domain rules, group CRUD & cascade use cases, API endpoints, strict catalog validation, backup export/import compatibility, and architecture boundaries; TypeScript typecheck + Vite build passing.
- **S5**: Educational documentation in `./docs/` (`docs/07-gestion-de-categorias-grupos.md` + updating `docs/02-notas-markdown-y-persistencia.md`) explaining what, why, and step-by-step reproduction from scratch.

## Tasks

- [x] **T1** (S2, S3) | Route: inline | Commit: pending (sandbox read-only `.git/refs`) — Backend domain (`Group` entity, exceptions, `GroupRepositoryPort`), Alembic migration `0006_create_groups_table`, ORM `GroupModel`, and `PostgresGroupRepository`.
- [x] **T2** (S2, S3, S4) | Route: inline | Commit: pending — Backend application use cases (`groups.py`, strict catalog validation in `notes.py` & `ingestion.py`, catalog merge in `graph.py`, backup export/import in `backup.py` & `postgres_backup_repository.py`), presentation router/schemas/DI (`/api/v1/groups`), and unit tests (`test_groups.py`, 141 tests passing).
- [x] **T3** (S1, S2) | Route: inline | Commit: pending — Frontend shared group types/service, `GroupSettingsPanel` + `useGroupsSettings` in `SettingsWorkspace`, and CSS styles.
- [x] **T4** (S1, S2, S4) | Route: inline | Commit: pending — Frontend strict catalog integration in `Notes` (removed `localStorage` & inline creation, added color/description + Settings shortcut), `Chat`, `Learning`, and `Graph` (custom category colors), `tsc --noEmit && vite build` passing.
- [x] **T5** (S5) | Route: inline | Commit: pending — Educational documentation (`docs/07-gestion-de-categorias-grupos.md` and `docs/02-notas-markdown-y-persistencia.md`) and independent verification for high-risk migration/backup/cascade items (all 5 verifier bugs and edge cases fixed and re-verified).

## Log

- **L1**: User request: "Crea un panel de configuración para poder agregar categorías en la parte de Group que actualmente solo tiene general y me gustaría más enfocado"
- **L2**: Clarification answer (A1): "(Recommended) Catálogo en PostgreSQL (nombre + color y descripción opcionales) gestionado en Settings, sincronizado con Notes, Chat, Learning, Graph y backups, permitiendo solo elegir de ese catálogo en Notes (sin creación suelta)"
- **L3**: Verification notes: Independent verifier flagged 5 bugs (GraphNodeInspector neighbor colors, case-insensitive rename/delete cascade, backup `description: null`, docs inconsistencies, Docker `uv run --no-dev`) and edge cases (atomic DB transactions, backup group validation/tampered `is_default`, real SQLAlchemy repo tests). All fixed and re-verified: Backend 143 passed (pytest), Frontend `tsc --noEmit && vite build` passed; git branch/commits remain for user outside sandbox (`.git/refs/` locked by sandbox).
