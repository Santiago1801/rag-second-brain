# 02 — Persistencia de Documentos, CRUD de Notas Markdown y Editor Guiado

Este documento explica **qué se construyó**, **por qué se tomaron estas decisiones de diseño** y **cómo recrear y verificar paso a paso** la Fase 1 (Iteración 2): persistencia unificada de documentos en PostgreSQL, guardado en archivos `.md` locales con frontmatter YAML y editor Markdown guiado con vista previa en vivo.

Para consultar el alcance general y la hoja de ruta por fases, revisa [docs/planeacion.md](planeacion.md). Para el setup inicial del monorepo, consulta [docs/01-setup-inicial.md](01-setup-inicial.md).

---

## 1. Qué se construyó

Se implementó el flujo completo de creación, lectura, filtrado, edición y eliminación de notas Markdown con **doble persistencia coordinada** (archivos `.md` en `data/notes/` + registros estructurados en la tabla `documents` de PostgreSQL) y un **editor guiado en React** listo para usuarios que no memorizan sintaxis Markdown.

### Capacidades agregadas

| Capa | Componentes creados | Responsabilidad |
|---|---|---|
| **Backend — Dominio** | `domain/entities/note.py`, `domain/services/markdown_frontmatter.py`, `domain/ports/note_ports.py`, `domain/exceptions.py` | Entidad inmutable `Note`, validaciones puras, slug ASCII, normalización de etiquetas, hash SHA-256 (`content_hash`), códec YAML frontmatter sin dependencias externas, extractor de `[[wikilinks]]` y puertos segregados. |
| **Backend — Aplicación** | `application/use_cases/notes.py` | Cinco casos de uso (`CreateNoteUseCase`, `ListNotesUseCase`, `GetNoteUseCase`, `UpdateNoteUseCase`, `DeleteNoteUseCase`) con compensación de archivos ante fallos en base de datos. |
| **Backend — Infraestructura** | `infrastructure/db/models.py`, `session.py`, `postgres_note_repository.py`, `infrastructure/storage/local_note_storage.py`, migración `0002_create_documents_table.py` | Modelo SQLAlchemy 2.0 `DocumentModel`, repositorio PostgreSQL con `JSONB` para etiquetas, almacenamiento local seguro en `data/notes/` y migración Alembic versionada. |
| **Backend — Presentación** | `presentation/schemas/notes.py`, `presentation/routers/notes.py`, `dependencies.py`, `main.py` | Endpoints REST `/api/v1/notes`, inyección de dependencias y traducción de `NoteNotFoundError` (HTTP `404`) e `InvalidNoteError` (HTTP `422`). |
| **Frontend — Módulo Notes** | `shared/api/client.ts`, `shared/types/note.ts`, `notes/services/notesService.ts`, `notes/utils/markdownInsert.ts`, `notes/hooks/useNotes.ts`, `notes/components/*`, `notes/NotesWorkspace.tsx` | Interfaz de dos columnas con filtro por grupo, barra guiada de Markdown (encabezados, formato, listas, código, tablas, callouts, `[[wikilinks]]`), modos *Edit / Split / Preview* y vista previa segura en vivo. |

---

## 2. Por qué se diseñó así

### Flujo de datos al crear una nota (`POST /api/v1/notes`)

```text
NoteEditorPanel (React)
      │  POST /api/v1/notes
      ▼
notes.py (FastAPI Router + Pydantic DTO)
      │
      ▼
CreateNoteUseCase (application/)
      ├── 1. Note.create(...)               → valida título, genera slug, file_path y SHA-256
      ├── 2. NoteFileStoragePort.write_note → escribe data/notes/<slug>-<id8>.md con frontmatter
      └── 3. NoteRepositoryPort.save        → inserta metadatos y contenido en PostgreSQL
              │
              └─ Si falla PostgreSQL → delete_note(...) elimina el archivo .md recién creado
```

### Decisiones técnicas y alternativas descartadas

| Decisión | Principio / Motivo | Alternativa descartada |
|---|---|---|
| **Doble persistencia: `.md` local + tabla `documents` en PostgreSQL** | Los archivos en `data/notes/*.md` son portables, legibles por cualquier editor (Obsidian, VS Code) y fáciles de respaldar. PostgreSQL aporta filtrado rápido por grupo/etiqueta, control de `content_hash`, estado de indexación y base común para importaciones (`.pdf`, `.docx`, `.txt`) y futuras tablas de chunks/grafo. | Guardar notas solo en base de datos (pierde portabilidad en Markdown) o solo en archivos sin tabla relacional (complica búsquedas, filtros y trazabilidad de indexación). |
| **Puertos segregados `NoteRepositoryPort` y `NoteFileStoragePort`** | Principio de Segregación de Interfaces (ISP) e Inversión de Dependencias (DIP): separar persistencia SQL del sistema de archivos permite probar todos los casos de uso con fakes en memoria en milisegundos, sin levantar PostgreSQL ni tocar el disco real. | Un servicio monolítico `NoteManager` que mezcla SQLAlchemy y `Path.write_text()` en la misma clase. |
| **Hash SHA-256 (`content_hash`) sobre título y contenido** | Permite indexación incremental en la siguiente iteración RAG: `with_updates()` recalcula el hash y solo cambia `indexing_status` de `indexed` a `pending` si cambió el texto indexable. Editar únicamente grupo o etiquetas evita reindexaciones costosas. | Reindexar la nota completa ante cualquier guardado, incluso cambios de etiquetas o sin cambios reales. |
| **Compensación explícita ante fallos de DB** | Al crear o actualizar, si `repository.save()` falla tras escribir en disco, el caso de uso revierte el cambio en el sistema de archivos (borra el archivo nuevo o restaura el anterior), evitando archivos huérfanos en `data/notes/`. | Ignorar el error de sincronización y dejar archivos `.md` desalineados con PostgreSQL. |
| **Protección contra *path traversal* en `LocalMarkdownNoteStorage`** | Toda ruta relativa se normaliza con `PurePosixPath`, rechaza `..`, rutas absolutas o fuera de `notes/`, y valida `candidate.is_relative_to(notes_dir)` tras `resolve()`. | Concatenar `data_dir / relative_path` directamente (vulnerable a rutas como `../../archivo`). |
| **Códec YAML frontmatter y extractor `[[wikilinks]]` en Python puro (`stdlib`)** | Mantiene `domain/` 100 % libre de librerías externas (verificado por `test_architecture_boundaries.py`) y escapa de forma segura títulos con `:`, `#` o comillas usando sintaxis compatible con YAML 1.2. | Importar `PyYAML` dentro de `domain/`, rompiendo la pureza del núcleo. |
| **`react-markdown` + `remark-gfm` en el frontend** | Renderiza Markdown directamente a elementos React seguros (sin `dangerouslySetInnerHTML`), mitigando XSS de raíz y habilitando tablas y listas de tareas (*GitHub Flavored Markdown*). | Convertir Markdown a HTML crudo e inyectarlo con `dangerouslySetInnerHTML`. |
| **`Dockerfile` determinista con `uv.lock` y `uv sync --frozen --no-dev`** | Garantiza que el contenedor instale exactamente las mismas versiones resueltas localmente, evitando derivas inesperadas en despliegues. | Ejecutar `uv sync --no-dev` sin copiar `uv.lock`. |

---

## 3. Cómo recrearlo paso a paso desde cero

Esta sección asume que completaste [docs/01-setup-inicial.md](01-setup-inicial.md).

### Paso 1 — Instalar dependencias de vista previa Markdown en el frontend

Desde la carpeta `frontend/`, instala `react-markdown` y `remark-gfm`:

```powershell
cd frontend
npm install react-markdown remark-gfm
```

| Paquete | Para qué sirve |
|---|---|
| `react-markdown` | Convierte texto Markdown en un árbol seguro de componentes React sin inyectar HTML crudo. |
| `remark-gfm` | Plugin que agrega soporte para *GitHub Flavored Markdown*: tablas, listas de verificación (`- [ ]`), tachado y enlaces automáticos. |

### Paso 2 — Estructura de archivos agregados

```text
backend/
├── Dockerfile                                        # Actualizado: copia uv.lock y usa --frozen
├── alembic/
│   ├── env.py                                        # Actualizado: target_metadata = Base.metadata
│   └── versions/
│       └── 0002_create_documents_table.py            # Migración tabla documents + índices
├── src/rag_brain/
│   ├── domain/
│   │   ├── exceptions.py                             # + NoteNotFoundError, InvalidNoteError
│   │   ├── entities/note.py                          # Entidad Note, enums y funciones puras
│   │   ├── ports/note_ports.py                       # NoteRepositoryPort, NoteFileStoragePort
│   │   └── services/markdown_frontmatter.py          # Frontmatter YAML + extract_wikilinks
│   ├── application/use_cases/notes.py                # 5 casos de uso CRUD con compensación
│   ├── infrastructure/
│   │   ├── db/
│   │   │   ├── models.py                             # Base + DocumentModel (JSONB en PostgreSQL)
│   │   │   ├── session.py                            # Engine + sessionmaker
│   │   │   └── postgres_note_repository.py           # Adaptador SQLAlchemy de NoteRepositoryPort
│   │   └── storage/local_note_storage.py             # Adaptador filesystem en data/notes/
│   └── presentation/
│       ├── dependencies.py                           # Cableado DI de repositorios y casos de uso
│       ├── main.py                                   # Router notes + handlers 404 / 422
│       ├── routers/notes.py                          # Endpoints GET/POST/PUT/DELETE /api/v1/notes
│       └── schemas/notes.py                          # DTOs Pydantic v2
└── tests/unit/
    ├── test_note_domain.py                           # Reglas puras, frontmatter y wikilinks
    ├── test_note_use_cases.py                        # Casos de uso y rollback con fakes
    ├── test_local_note_storage.py                    # Disco real (tmp_path) + path traversal
    └── test_notes_api.py                             # Contrato de router, OpenAPI y errores

frontend/src/
├── App.tsx                                           # Activa NotesWorkspace como vista inicial
├── styles.css                                        # Estilos del workspace de notas y editor
├── shared/
│   ├── api/client.ts                                 # GET, POST, PUT, DELETE + soporte 204
│   └── types/note.ts                                 # Contratos estrictos de Note
└── notes/
    ├── NotesWorkspace.tsx                            # Contenedor conectado a useNotes
    ├── hooks/useNotes.ts                             # Estado de lista, filtro, borrador y CRUD
    ├── services/notesService.ts                      # Cliente tipado hacia /api/v1/notes
    ├── utils/markdownInsert.ts                       # Inserción pura de snippets en el cursor
    └── components/
        ├── NoteListSidebar.tsx                       # Filtros por grupo, botón nueva nota y lista
        ├── MarkdownToolbar.tsx                       # Barra guiada + selector Edit/Split/Preview
        ├── MarkdownPreview.tsx                       # Vista previa react-markdown + remark-gfm
        └── NoteEditorPanel.tsx                       # Metadatos, editor, vista previa y acciones
```

### Paso 3 — Aplicar la migración de base de datos

La migración `0002_create_documents_table.py` encadena sobre `0001_enable_pgvector` y crea la tabla `documents` con índices sobre `group_name`, `source_type`, `updated_at` y `content_hash`.

Si ejecutas con **Docker Compose**:

```powershell
# 1. Reconstruir e iniciar los contenedores en segundo plano
docker compose up --build -d

# 2. Aplicar migraciones pendientes en PostgreSQL
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

Si ejecutas el **backend en local** contra PostgreSQL corriendo en `localhost:5432`:

```powershell
cd backend
uv run python -m alembic upgrade head
```

---

## 4. Cómo verificar que funciona

### 4.1 Pruebas unitarias y linter del backend (sin PostgreSQL ni LM Studio)

```powershell
cd backend
uv run python -m pytest -v
uv run ruff check .
```

Resultado esperado:
- Todas las pruebas unitarias pasan (incluyendo `test_architecture_boundaries.py`, reglas de dominio, casos de uso con compensación y protección contra *path traversal*).
- `ruff check .` finaliza con `All checks passed!`.

### 4.2 Verificación de tipos y compilación del frontend

```powershell
cd frontend
npx tsc --noEmit
npm run build
```

Resultado esperado: cero errores de TypeScript en modo estricto y generación limpia en `frontend/dist/`.

### 4.3 Prueba end-to-end del CRUD y archivo `.md` generado

Con Docker Compose levantado y las migraciones aplicadas:

1. Abre `http://localhost:5173`. La sección **Notes** aparece activa por defecto.
2. Completa **Title** (ej. `Arquitectura Hexagonal`), **Group** (`Backend`), **Tags** (`fastapi, solid`) y usa la barra guiada para insertar encabezados, una tabla, una lista de tareas y un enlace `[[PostgreSQL]]`.
3. Haz clic en **Create Note** (o presiona `Ctrl+S`).
4. Verifica que aparece el aviso `Saved to data/notes/arquitectura-hexagonal-<id>.md` y comprueba el archivo real en tu disco:

```powershell
Get-ChildItem data\notes\*.md
Get-Content (Get-ChildItem data\notes\*.md | Select-Object -First 1)
```

Deberías ver el frontmatter YAML (`id`, `title`, `group`, `tags`, `created_at`, `updated_at`) seguido exactamente por tu contenido Markdown.

5. También puedes probar el CRUD directamente vía PowerShell contra la API:

```powershell
# Crear primero la categoría en Settings/API (o usar "General" por defecto)
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/groups" `
  -ContentType "application/json" `
  -Body '{"name":"Estudio","color":"#10b981","description":"Notas de estudio"}'

# Crear una nota en esa categoría
$created = Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/notes" `
  -ContentType "application/json" `
  -Body '{"title":"Nota de prueba","group_name":"Estudio","tags":["rag","postgres"],"content":"# Hola\n\nVer [[Embeddings]]."}'

$created

# Listar notas filtradas por grupo
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/notes?group=Estudio"

# Eliminar la nota creada
Invoke-RestMethod -Method Delete -Uri "http://localhost:8000/api/v1/notes/$($created.id)"
```

---

## 5. Actualización: Selector de etiquetas con badges y gestión de grupos

### Qué cambió

Se reemplazaron los campos de texto libre (`input` separado por comas para etiquetas y `datalist` nativo para grupos) por controles dedicados en el espacio de trabajo de notas:

- **API (`GET /api/v1/notes`)**: `NoteListResponse` incluye ahora el arreglo `tags` con todas las etiquetas distintas existentes en la base de conocimiento (ordenadas de forma insensible a mayúsculas), manteniéndolo completo incluso cuando se filtra por `?group=` o `?tag=`, de igual forma que `groups`.
- **Etiquetas como badges (`TagSelector`)**: muestra las etiquetas seleccionadas como badges removibles (`#tag` + botón `×`), despliega sugerencias filtradas con etiquetas ya usadas y permite crear nuevas etiquetas escribiendo y confirmando con `Enter`, coma (`,`), haciendo clic en `+ Create tag "..."` o al perder foco (evitando perder una etiqueta escrita al pulsar directamente **Save Note**).
- **Selector de grupos (`GroupSelector` + barra lateral)**:
  - En el editor y en la caja de importación, el campo **Group** usa un combobox con búsqueda, indicador de color, descripción opcional y marca visual (`✓`) para el grupo activo, operando en **modo catálogo estricto** sincronizado con PostgreSQL.
  - La creación, edición y eliminación de categorías se gestiona de forma centralizada en **Settings & Status → Categories & Groups** (con acceso directo `Manage` desde la barra lateral y desde el pie del combobox). Consulta la guía completa en [07-gestion-de-categorias-grupos.md](07-gestion-de-categorias-grupos.md).
  - Las tarjetas de la lista lateral renderizan el grupo con su color configurado y las etiquetas de cada nota como badges compactos (hasta 3 badges + contador `+N`).

### Por qué se diseñó así

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| **Catálogo de grupos persistido en PostgreSQL y etiquetas derivadas de `documents.tags`** | Las categorías (`groups`) estructuran toda la app (Notes, Chat, Learning, Graph y backups `.zip`), por lo que viven en su propia tabla con color y descripción ([ver guía 07](07-gestion-de-categorias-grupos.md)). Las etiquetas siguen siendo livianas y flexibles en `documents.tags` (`JSONB`). | Mantener grupos vacíos en `localStorage` (no sincronizaban entre módulos ni sobrevivían a backups) o normalizar etiquetas de forma rígida. |
| **Helpers puros en `metadataHelpers.ts` y componentes presentacionales** | Mantiene la normalización (`normalizeGroupName`, `normalizeTagName`) y deduplicación insensible a mayúsculas fuera de la UI, cumpliendo SRP y facilitando pruebas y reutilización. | Mezclar lógica de normalización directamente dentro de `NoteEditorPanel` y `NoteListSidebar`. |

### Archivos creados y modificados

- **Backend**:
  - `backend/src/rag_brain/presentation/schemas/notes.py` — agrega `tags: list[str]` a `NoteListResponse`.
  - `backend/src/rag_brain/presentation/routers/notes.py` — calcula el catálogo global ordenado de `tags` en `list_notes`.
  - `backend/tests/unit/test_notes_api.py` — pruebas unitarias para `tags` ordenadas y sin duplicados con y sin filtros `group`/`tag`.
- **Frontend**:
  - `frontend/src/shared/types/note.ts` — extiende `NoteListResponse` con `tags?: string[]`.
  - `frontend/src/notes/utils/metadataHelpers.ts` *(nuevo)* — utilidades puras de normalización y fusión de etiquetas/grupos.
  - `frontend/src/notes/components/TagSelector.tsx` *(nuevo)* — selector multi-etiqueta con badges, autocompletado, creación y navegación por teclado.
  - `frontend/src/notes/components/GroupSelector.tsx` *(nuevo)* — combobox reutilizable de grupos (modo estándar y compacto) en modo catálogo estricto con color, descripción y acceso a Settings.
  - `frontend/src/notes/hooks/useNotes.ts` — actualiza `NoteDraft` (`tags: string[]`), consume el catálogo `/api/v1/groups`, administra `availableTags`, `registerTag` y detección `isDirty`.
  - `frontend/src/notes/components/NoteEditorPanel.tsx`, `frontend/src/notes/components/NoteListSidebar.tsx`, `frontend/src/notes/NotesWorkspace.tsx` — integran los selectores, acceso directo `Manage` hacia Settings y badges en la lista lateral.
  - `frontend/src/styles.css` — estilos de badges, comboboxes, popovers e indicadores de color de categorías.

### Verificación

```powershell
# Backend: pruebas unitarias y linter
cd backend
uv run python -m pytest -v
uv run ruff check .

# Frontend: verificación de tipos estrictos y compilación
cd ..\frontend
npx tsc --noEmit
npm run build
```

En la interfaz (`http://localhost:5173`):
1. En **Settings & Status → Categories & Groups** (o pulsando **Manage** en la barra lateral de Notes), crea una categoría nueva (ej. `Architecture`), vuelve a **Notes** y verifica que aparece en los filtros y en el selector del editor e importador con su color y descripción.
2. En el editor, agrega etiquetas existentes desde el desplegable de **Tags** y escribe una nueva presionando `Enter` o `,`; comprueba que se muestran como badges removibles y aparecen en la tarjeta lateral al guardar.

---

## 6. Actualización: carpetas por categoría, borrado desde la lista y guardado directo de la categoría

### Qué cambió

- **Carpetas desplegables**: la lista lateral agrupa las notas por categoría, en el orden del catálogo, con su color y la cantidad de notas. Solo se abre automáticamente la carpeta de la nota activa. Al buscar, se muestran abiertas todas las carpetas con resultados.
- **Borrado desde la lista**: cada nota tiene un botón de papelera con confirmación en la misma fila. Borrar una nota que no está abierta conserva lo que se esté editando.
- **Guardado directo de la categoría**: al elegir una categoría en una nota existente, se guarda en el momento. Si hay cambios sin guardar en título, etiquetas o contenido, siguen pendientes hasta pulsar **Save**. En una nota nueva, la categoría se guarda al pulsar **Create**.

### Por qué se diseñó así

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| Enviar solo `group_name` en `PUT /api/v1/notes/{id}` | El endpoint ya admite actualizaciones parciales, así que no se guarda texto a medio escribir. | Guardar la nota completa al cambiar la categoría. |
| Agrupar con la función pura `buildNoteFolders` | Separa la regla de agrupación de la interfaz (SRP) y no requiere cambios en la API. | Agrupar dentro del componente o crear un endpoint nuevo. |

### Archivos

- `frontend/src/notes/utils/noteFolders.ts` *(nuevo)*: agrupa las notas por categoría.
- `frontend/src/notes/components/NoteListItem.tsx` *(nuevo)*: fila de nota con borrado y confirmación.
- `frontend/src/notes/components/NoteListSidebar.tsx`: carpetas desplegables.
- `frontend/src/notes/hooks/useNotes.ts`: operaciones `changeCategory` y `removeNote`.

### Verificación

1. Ejecuta `npm run build` en `frontend/`.
2. En **Notes**, abre y cierra carpetas, y busca una nota que esté en una carpeta cerrada.
3. Edita el contenido de una nota sin guardar y cambia su categoría: la nota pasa a la otra carpeta y el editor sigue mostrando `Unsaved changes`.
4. Borra desde la lista otra nota distinta: el texto sin guardar se conserva.

---

## 7. Actualización: enlaces a secciones y exportación de documentos

### Qué cambió

- **Enlaces a secciones**: un índice como `[Planes y precios](#1-planes-y-precios)` ahora lleva a ese título dentro de la vista previa. Antes los títulos no tenían `id` y el enlace abría otra pestaña con la aplicación.
- **Exportación por documento**: el botón **Export** de cada nota guardada ofrece Markdown (`.md`) y PDF, mediante el diálogo de impresión del navegador. Se exporta el texto que está en el editor, incluso si tiene cambios sin guardar.

El respaldo `.zip` de **Settings** sigue siendo la forma de guardar y restaurar toda la base. El `.md` exportado contiene solo el texto, sin el frontmatter interno.

### Por qué se diseñó así

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| Plugin de rehype propio (`rehypeHeadingAnchors`) con las reglas de GitHub | Es una función pura y corta, conserva los acentos y sirve igual para la vista previa y el PDF. El prefijo `heading-` evita choques con los `id` de la aplicación. | Instalar `rehype-slug`, que además no corrige los enlaces. |
| PDF con el diálogo de impresión, desde un `iframe` con sus propios estilos | No agrega dependencias, funciona sin conexión y el texto del PDF se puede seleccionar. | Generarlo en el backend o con una librería de capturas. |
| Pruebas con `node --test` | Node 22.18 o posterior ejecuta TypeScript directamente, así que no hace falta otra dependencia. | Instalar un framework de pruebas para dos utilidades puras. |

### Archivos

- `frontend/src/notes/utils/headingAnchors.ts` *(nuevo)*: `id` de los títulos y destino de los enlaces.
- `frontend/src/notes/utils/exportFilename.ts` *(nuevo)*: nombre de archivo válido a partir del título.
- `frontend/src/notes/services/printDocument.tsx` *(nuevo)*: documento para imprimir o guardar como PDF.
- `frontend/src/notes/hooks/useNoteExport.ts` y `frontend/src/notes/components/ExportMenu.tsx` *(nuevos)*: menú **Export**.
- `frontend/src/shared/utils/saveBlob.ts` *(nuevo)*: descarga compartida con el respaldo `.zip`.
- `frontend/tests/` *(nuevo)*: pruebas de las utilidades puras.

### Verificación

```powershell
cd frontend
npm test
npm run build
```

1. Abre una nota con índice y pulsa uno de sus enlaces en la vista previa: se desplaza hasta la sección.
2. Pulsa **Export → Markdown (.md)** y comprueba el archivo descargado.
3. Pulsa **Export → PDF or print** y elige *Guardar como PDF* como destino.
