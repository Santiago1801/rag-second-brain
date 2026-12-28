# Cristal UI Redesign

Feature: Apple-guided glass interface ("Cristal") over a starfield for the whole React frontend, keeping every existing capability.
Branch: `feat/cristal-ui` (from `main`) | Delivery: `ask-on-risk` | Test runner: none in `frontend/` (exception to test-first: `tsc --noEmit`, `vite build`, pure-function assertions and browser renders against a mock API)
Design source: canvas `2714c04e-47e2-47f9-84f6-942af39329f7`

## Specs

- **S1**: "Listo, empieza la implementación de esta nueva interfaz" — implement the approved "Cristal" views in `frontend/src`: "Me gusta Cristal, empecemos con las otras vistas en base a ese".
- **S2**: Background: "No, me gusta solo las estrellas y después de cierto tiempo que pase un fugaz". No galaxy. Motion disabled under `prefers-reduced-motion` (assumption).
- **S3**: Notes editor: "el editor que hay actualmente donde puedo hacer markdowns y me sugiere botones tipo word, con el preview a la par". All toolbar actions and Edit/Split/Preview remain, Split by default.
- **S4**: No existing capability is lost in Notes, Chat, Graph, Learning or Settings (assumption derived from the user's S3 correction).
- **S5**: Follow `AGENTS.md`: typed layers, no direct `fetch` in components, documentation in `docs/` (what, why, how to recreate).
- **S6**: The user's uncommitted backup/restore work stays untouched and out of these commits.

## Tasks

- [x] **T1** (S1, S2) | Route: inline | Commit: 8488652 — Tokens, starfield, header navigation, shared controls.
- [x] **T2** (S1, S3, S4) | Route: inline | Commit: 70a7109 — Notes list, editor and Connections view.
- [x] **T3** (S1, S4) | Route: inline | Commit: 70a7109 — Chat with Sources panel.
- [x] **T4** (S1, S4) | Route: inline | Commit: 70a7109 — Graph with floating panels.
- [x] **T5** (S1, S4) | Route: inline | Commit: 85700c6 — Learning hub, review, quiz, drafts and deck.
- [x] **T6** (S1, S4, S6) | Route: inline | Commit: 9abe6c9 — Settings tabs.
- [x] **T7** (S5) | Route: inline | Commit: eb00ffd — `docs/08-interfaz-cristal.md` and index references.

## Log

- **L1** (2026-12-21): User request: "Listo, empieza la implementación de esta nueva interfaz"
- **L2**: Route evidence: one shared visual system, no independent parallel units; written inline. `BackupRestorePanel.tsx` has uncommitted user edits, so it is restyled through CSS only.
- **L3** (2026-12-21): Evidence: `npm run build` passed. Browser scripts against a mock API passed: notes/chat/graph 37 checks, learning 29, settings 12, restore flow 3. Twelve views at 390 px had no horizontal overflow. Wikilink, citation and neighborhood helpers passed assertions. Not run against the real API or LM Studio.
