# 07 — Gestión de Categorías (Groups) desde Settings y Catálogo Estricto

Se incorporó un catálogo persistido de categorías (`groups`) en PostgreSQL gestionado desde un panel dedicado en **Settings & Status**. Este catálogo centraliza el nombre, color opcional y descripción opcional de cada categoría, se sincroniza con **Notes**, **Import**, **RAG Chat**, **Learning Mode**, **Knowledge Graph** y **Backups (`.zip`)**, y reemplaza la creación ad-hoc de grupos sueltos por un **modo catálogo estricto** que mantiene la base de conocimiento enfocada y libre de duplicados.

---

## 1. Qué se construyó y qué problema resuelve

Anteriormente, los grupos (`group_name`) solo existían como texto libre dentro de `documents.group_name` (con `"General"` como único valor por defecto). Si no había notas creadas en otras categorías, la interfaz mostraba únicamente `General`, y crear grupos temporales en `localStorage` provocaba inconsistencias:

- Los grupos nuevos no eran visibles en **RAG Chat**, **Learning Mode** ni **Knowledge Graph** hasta guardar una nota con ese nombre.
- No existía una forma segura de **renombrar** o **eliminar** una categoría actualizando notas, frontmatter Markdown, chats y mazos asociados.
- No se podían asignar **colores** ni **descripciones** enfocadas para distinguir clústeres temáticos.
- Los grupos vacíos no sobrevivían a una migración mediante respaldo `.zip`.

Con este cambio:
- **PostgreSQL (`groups`)** es la fuente única de verdad del catálogo de categorías.
- La categoría **`General`** se siembra automáticamente y está protegida contra renombrado y eliminación (sí permite ajustar su color y descripción).
- **Renombrar** una categoría actualiza en una sola transacción SQL las tablas `groups`, `documents`, `chat_conversations` y `study_decks` (de forma insensible a mayúsculas) y sincroniza a continuación el frontmatter YAML de los archivos `data/notes/*.md` afectados.
- **Eliminar** una categoría reasigna de forma transaccional en PostgreSQL sus documentos, chats y mazos a `General` y sincroniza el frontmatter `.md` local.
- En **Notes** e **Import**, `GroupSelector` opera en **modo catálogo estricto**: muestra el color y la descripción de cada categoría configurada y ofrece un acceso directo (`Manage categories in Settings →`) para administrar el catálogo sin crear grupos accidentales.

---

## 2. Por qué se diseñó así

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| **Tabla `groups` en PostgreSQL con índice único `LOWER(name)`** | Garantiza unicidad insensible a mayúsculas, persistencia real multi-módulo y respaldo automático en `.zip` sin depender de `localStorage`. | Guardar grupos en `localStorage` o `settings.json` (no se sincroniza entre dispositivos ni se respalda junto a la base de datos). |
| **Arquitectura Hexagonal (`Group` + `GroupRepositoryPort`)** | Mantiene reglas de negocio (normalización, validación hex `#RRGGBB`, protección de `General`) en Python puro dentro de `domain/`, sin acoplar casos de uso a SQLAlchemy ni FastAPI. | Validar e insertar directamente desde los routers FastAPI. |
| **Cascada sincronizada DB + frontmatter YAML (`.md`)** | `data/notes/*.md` es la fuente local legible en disco; al renombrar o borrar una categoría, los casos de uso reescriben `group:` en el frontmatter de cada nota afectada para evitar desincronización. | Actualizar solo PostgreSQL dejando los archivos `.md` con el nombre anterior. |
| **Validación estricta en `CreateNoteUseCase`, `UpdateNoteUseCase` e `ImportDocumentUseCase`** | Impide errores de tipeo o categorías fantasma si alguien llama a la API directamente, y canoniza mayúsculas/minúsculas contra el catálogo. | Confiar únicamente en restricciones visuales del frontend. |
| **Compatibilidad retroactiva en migración `0006` y backups `.zip`** | Tanto la migración Alembic como la restauración de respaldos antiguos sin tabla `groups` siembran `General` y rellenan automáticamente cualquier categoría ya presente en documentos, chats o mazos. | Exigir backups nuevos o borrar grupos previos al migrar. |

---

## 3. Estructura de archivos creados y modificados

```text
backend/
├── alembic/versions/
│   └── 0006_create_groups_table.py          # Tabla groups, seed de General y backfill
├── src/rag_brain/
│   ├── domain/
│   │   ├── entities/group.py                # Entidad Group, validaciones puras y UNSET
│   │   ├── exceptions.py                    # GroupNotFoundError, GroupAlreadyExistsError, InvalidGroupError, ProtectedGroupError
│   │   └── ports/group_port.py              # Contrato GroupRepositoryPort (ISP)
│   ├── application/use_cases/
│   │   ├── groups.py                        # List/Create/Update/DeleteGroupUseCase + resolve_catalog_group_name
│   │   ├── notes.py                         # Validación de catálogo y fusión de grupos en ListNotesUseCase
│   │   ├── ingestion.py                     # Validación de catálogo al importar documentos
│   │   ├── graph.py                         # Inclusión de grupos del catálogo en KnowledgeGraph
│   │   └── backup.py                        # Agrega "groups" a EXPECTED_TABLES
│   ├── infrastructure/db/
│   │   ├── models.py                        # ORM GroupModel
│   │   ├── postgres_group_repository.py     # Implementación SQLAlchemy de GroupRepositoryPort
│   │   └── postgres_backup_repository.py    # Exportación/restauración de groups + backfill retroactivo
│   └── presentation/
│       ├── schemas/groups.py                # Schemas Pydantic para /api/v1/groups
│       ├── routers/groups.py                # Endpoints GET/POST/PUT/DELETE /api/v1/groups
│       ├── routers/notes.py                 # Delega listado de grupos a ListNotesUseCase
│       ├── dependencies.py                  # Inyección de PostgresGroupRepository en casos de uso
│       └── main.py                          # Registro de router y handlers HTTP 404/409/422
└── tests/unit/
    └── test_groups.py                       # Pruebas unitarias de dominio, casos de uso, API y backup

frontend/src/
├── shared/
│   ├── types/group.ts                       # Tipos GroupCategory y paleta GROUP_COLOR_PRESETS
│   └── services/groupsService.ts            # Cliente HTTP tipado para /api/v1/groups
├── settings/
│   ├── hooks/useGroupsSettings.ts           # Estado CRUD de categorías en Settings
│   ├── components/GroupSettingsPanel.tsx    # Panel presentacional de alta, edición y borrado seguro
│   └── SettingsWorkspace.tsx                # Monta GroupSettingsPanel y recarga tras restore
├── notes/
│   ├── hooks/useNotes.ts                    # Consume /api/v1/groups (sin localStorage)
│   ├── components/GroupSelector.tsx         # Selector estricto con color, descripción y acceso a Settings
│   ├── components/NoteListSidebar.tsx       # Pills con color y botón Manage hacia Settings
│   ├── components/NoteEditorPanel.tsx       # Selector de categoría conectado al catálogo
│   └── NotesWorkspace.tsx                   # Conecta onOpenSettings
├── graph/
│   ├── utils/groupColors.ts                 # Prioriza color configurado y cae a hash determinista
│   ├── hooks/useKnowledgeGraph.ts           # Carga mapa de colores desde /api/v1/groups
│   ├── components/NeuralGraphCanvas.tsx     # Renderiza nodos y leyenda con colores configurados
│   ├── components/GraphNodeInspector.tsx    # Muestra badge de categoría con su color configurado
│   └── GraphWorkspace.tsx                   # Pasa groupColors a canvas e inspector
├── App.tsx                                  # Conecta salto directo de Notes a Settings
└── styles.css                               # Estilos del panel, selector de color y combobox
```

---

## 4. Cómo recrearlo y ejecutarlo paso a paso desde cero

### Paso 1 — Aplicar la migración de base de datos (`0006_create_groups_table`)

Con PostgreSQL levantado (`docker compose up -d postgres`), ejecuta las migraciones de Alembic para crear la tabla `groups`, sembrar `General` y migrar cualquier grupo existente:

```powershell
# Desde la raíz del repositorio (Docker)
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

O en ejecución local dentro de `backend/`:

```powershell
cd backend
uv run alembic upgrade head
```

> La revisión `0006_create_groups_table` (24 caracteres, compatible con `VARCHAR(32)` de `alembic_version`) es idempotente respecto a los datos existentes: si ya tenías documentos en categorías como `Backend` o `Study`, se registran automáticamente en `groups`.

### Paso 2 — Verificar la API de categorías (`/api/v1/groups`)

Con el backend corriendo en `http://localhost:8000`:

```powershell
# Listar categorías configuradas (incluye 'General' por defecto)
curl http://localhost:8000/api/v1/groups

# Crear una categoría enfocada con color y descripción
curl -X POST http://localhost:8000/api/v1/groups `
  -H "Content-Type: application/json" `
  -d '{"name":"Architecture","color":"#8b5cf6","description":"Clean Architecture, DDD y patrones de diseño"}'
```

Endpoints disponibles:

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/groups` | Lista categorías ordenadas (`General` primero, luego alfabético) con `document_count`. |
| `POST` | `/api/v1/groups` | Crea una categoría (`name`, `color?`, `description?`). Rechaza duplicados con `409`. |
| `PUT` | `/api/v1/groups/{group_id}` | Edita nombre, color o descripción; cascada automática a DB y `.md`. `General` bloquea cambio de nombre (`409`). |
| `DELETE` | `/api/v1/groups/{group_id}` | Elimina una categoría no protegida y reasigna sus documentos/chats/mazos a `General`. |

### Paso 3 — Ejecutar pruebas y compilación

```powershell
# Backend: pruebas unitarias (sin requerir PostgreSQL ni LM Studio)
cd backend
uv run python -m pytest -q

# Frontend: validación de tipos estrictos y build de producción
cd ..\frontend
npm run build
```

---

## 5. Checklist de verificación funcional en la UI

1. Abre **Settings & Status** → sección **Categories & Groups**.
2. Crea categorías enfocadas (ej. `Programming`, `Architecture`, `Study`) eligiendo color y descripción opcional.
3. Ve a **Notes**:
   - Comprueba que los filtros de la barra lateral muestran tus categorías con su punto de color y el botón **Manage** (sin botón `+ Group` suelto).
   - Abre el selector **Group** en el editor o en la caja de importación y verifica que solo aparecen las categorías del catálogo (con color, descripción y enlace `Manage categories in Settings →`).
4. Ve a **RAG Chat** y **Learning Mode** y verifica que el filtro **By Group** lista todas las categorías configuradas.
5. Ve a **Knowledge Graph** y comprueba que los nodos y la leyenda reflejan el color configurado en Settings para cada categoría.
6. En **Settings**, renombra una categoría con notas y confirma que tanto las notas en UI como el campo `group:` de sus archivos en `data/notes/*.md` se actualizan; luego elimina una categoría de prueba y verifica que sus notas pasan a `General`.
