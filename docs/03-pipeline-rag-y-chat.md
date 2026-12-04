# 03 — Pipeline RAG: Ingesta Multiformato, Búsqueda Híbrida y Chat con Citas

Este documento explica **qué se construyó**, **por qué se tomaron estas decisiones de diseño** y **cómo recrear y verificar paso a paso** la Fase 1 (Iteración 3): importación de archivos `.md`, `.txt` y `.pdf`, chunking consciente de Markdown, almacenamiento vectorial (`pgvector`) + léxico (`tsvector`) en PostgreSQL, fusión híbrida con **Reciprocal Rank Fusion (RRF)** y chat RAG con citas verificables e historial persistente.

Para consultar el alcance general y la hoja de ruta por fases, revisa [docs/planeacion.md](planeacion.md). Para las iteraciones anteriores, consulta [docs/01-setup-inicial.md](01-setup-inicial.md) y [docs/02-notas-markdown-y-persistencia.md](02-notas-markdown-y-persistencia.md).

---

## 1. Qué se construyó

Se completó el pipeline RAG de extremo a extremo sin depender de frameworks externos (sin LangChain ni LlamaIndex), respetando la Arquitectura Hexagonal y el desacoplamiento entre el modelo de chat y el modelo de embeddings.

| Capa | Componentes creados / actualizados | Responsabilidad |
|---|---|---|
| **Backend — Dominio** (`domain/`) | `entities/chunk.py`, `entities/chat.py`, `services/chunking.py`, `services/hybrid_fusion.py`, `services/rag_prompt.py`, `ports/rag_ports.py`, `exceptions.py` | Entidades puras (`ChunkDraft`, `DocumentChunk`, `SearchHit`, `RetrievedChunk`, `ChatConversation`, `ChatMessage`, `ChatCitation`), chunking consciente de encabezados Markdown y bloques de código, fusión híbrida **RRF**, constructor de prompts con citas estrictas `[1]` y puertos segregados (`typing.Protocol`). |
| **Backend — Aplicación** (`application/`) | `use_cases/ingestion.py`, `use_cases/chat.py`, actualización de `use_cases/notes.py` | Casos de uso `ImportDocumentUseCase`, `IndexDocumentUseCase`, `ReindexAllDocumentsUseCase`, `AskRagUseCase`, `ListConversationsUseCase`, `GetConversationUseCase` y `DeleteConversationUseCase`. |
| **Backend — Infraestructura** (`infrastructure/`) | `parsers/document_parsers.py`, `storage/local_import_storage.py`, `db/models.py`, `db/postgres_chunk_repository.py`, `db/postgres_chat_repository.py`, migración `0003_create_chunks_and_chat_tables.py` | Registro extensible de parsers (`.md`, `.txt`, `.pdf` con `pymupdf`), guardado seguro en `data/imports/`, tabla `document_chunks` (`vector` + `tsvector` generado + índice GIN) y persistencia de conversaciones/mensajes con `JSONB`. |
| **Backend — Presentación** (`presentation/`) | `schemas/rag.py`, `routers/documents.py`, `routers/chat.py`, `dependencies.py`, `main.py` | Endpoints `/api/v1/documents/*` y `/api/v1/chat/*`, inyección de dependencias y mapeo de excepciones de dominio (`415`, `422`, `409`, `404`). |
| **Frontend — Notes & Chat** (`frontend/src/`) | `shared/api/client.ts`, `shared/types/rag.ts`, actualización de `notes/`, nuevo módulo `chat/` (`ChatWorkspace`, `ConversationSidebar`, `ScopeFilterBar`, `CitationList`, `ChatMessageList`, `ChatComposer`) | Subida de archivos `.md/.txt/.pdf`, botones de indexación individual y reindexación total, interfaz de chat RAG con filtro por toda la base / grupo / documentos específicos, citas desplegables con puntaje RRF y salto directo para abrir la nota fuente. |

---

## 2. Por qué se diseñó así

### Flujo de datos del pipeline RAG

```text
[Ingesta e Indexación]
Archivo (.md/.txt/.pdf) ──▶ DocumentParserRegistry (pymupdf / UTF-8)
      │
      ├── Validación de texto mínimo (>= 20 caracteres no blancos; rechaza PDFs escaneados)
      ├── LocalImportStorage ──▶ data/imports/<slug>-<id8>.<ext>
      ├── NoteRepositoryPort ──▶ tabla documents (source_type = 'import')
      └── IndexDocumentUseCase
            ├── Valida coherencia de embedding_model / embedding_dimensions
            ├── chunk_document_text() (Markdown por encabezados / texto plano con solapamiento)
            ├── EmbeddingPort.embed_texts() (LM Studio / OpenAI / NVIDIA NIM)
            └── PostgresChunkRepository ──▶ tabla document_chunks (pgvector + tsvector GIN)

[Consulta RAG con Citas]
Pregunta + Alcance (Todo / Grupo / Documentos)
      ├── 1. EmbeddingPort.embed_texts([pregunta])
      ├── 2. Búsqueda vectorial: pgvector similitud coseno (1 - (embedding <=> :vec))
      ├── 3. Búsqueda léxica:   PostgreSQL tsvector + plainto_tsquery('simple', :q) + ts_rank_cd
      ├── 4. fuse_hybrid_results() ──▶ Reciprocal Rank Fusion (RRF, k = 60)
      ├── 5. build_rag_messages()  ──▶ Instrucciones estrictas de citas [1], [2] e idioma
      ├── 6. ChatModelPort.generate_reply()
      └── 7. ChatRepositoryPort    ──▶ Persiste conversación, mensajes y citas verificables
```

### Decisiones técnicas y alternativas descartadas

| Decisión | Principio / Motivo | Alternativa descartada |
|---|---|---|
| **Reciprocal Rank Fusion (RRF)** (`1 / (60 + rank)`) | La similitud coseno de `pgvector` (rango aproximado `0..1`) y el puntaje léxico `ts_rank_cd` de PostgreSQL usan escalas incompatibles. RRF fusiona exclusivamente por posición relativa, impulsa automáticamente los fragmentos relevantes en ambos motores y no requiere recalibrar pesos ante cada cambio de modelo de embeddings. | Promedio ponderado lineal de puntajes crudos (frágil ante cambios de escala entre modelos o longitudes de texto). |
| **Columna `vector` sin dimensión fija + validación de modelo en dominio** | Declarar `embedding vector` sin tamaño fijo permite cambiar de un modelo de 768 dimensiones (ej. `nomic-embed-text`) a uno de 1536 o 3072 dimensiones sin ejecutar `ALTER TABLE`. Para impedir mezclar espacios vectoriales incompatibles, `IndexDocumentUseCase` y `AskRagUseCase` consultan `get_active_embedding_metadata()` y lanzan `EmbeddingModelMismatchError` (HTTP `409`), guiando a una reindexación limpia con `POST /api/v1/documents/reindex?force=true`. | Fijar `vector(768)` en la migración (obliga a nuevas migraciones DDL al cambiar de modelo) o permitir insertar vectores de distintos modelos en la misma tabla (corrompe las búsquedas). |
| **Configuración `'simple'` en `tsvector` con columna generada almacenada** | La base de conocimiento mezcla notas en español, inglés, comandos CLI y nombres de funciones técnicas (`pgvector`, `ts_rank_cd`, `FastAPI`). El analizador `'simple'` evita *stemming* agresivo en un único idioma, indexa términos técnicos exactos con índice GIN y se actualiza automáticamente al insertar o reemplazar filas. | Usar el diccionario `'english'` o `'spanish'` (degrada el otro idioma y altera identificadores de código). |
| **`python-multipart` + `pymupdf` (`import pymupdf`) sin LangChain ni LlamaIndex** | `python-multipart` es el requisito estándar de FastAPI para formularios `multipart/form-data` (`UploadFile`). `pymupdf` extrae texto de PDFs en memoria en milisegundos. Evitar frameworks RAG mantiene control total sobre el chunking, los prompts de citas y las pruebas unitarias. | Instalar `langchain-community` o `llama-index` para envolver funciones de 30 líneas. |
| **Registro OCP de parsers (`DocumentParserRegistry`)** | Principio Abierto/Cerrado (OCP): agregar `.docx` en la Fase 4 consiste únicamente en registrar una función de extracción para `.docx` sin tocar los casos de uso ni los endpoints. | Condicionales `if/elif` repartidos dentro del router HTTP. |
| **Resiliencia ante LM Studio apagado durante la importación** | Si el usuario importa un PDF cuando el servidor local de embeddings no está encendido, `ImportDocumentUseCase` conserva el archivo en `data/imports/` y el registro en `documents` con `indexing_status = 'failed'`, devolviendo una advertencia (`indexing_warning`) en lugar de perder el archivo subido. El usuario puede indexarlo con un clic al encender LM Studio. | Abortar la subida y borrar el archivo cuando falla el proveedor de embeddings. |

---

## 3. Cómo crearlo y verificarlo paso a paso desde cero

### Paso 1 — Instalar `python-multipart` en el backend

Desde la carpeta `backend/`, agrega la dependencia requerida por FastAPI para `UploadFile` y `Form`, y actualiza `uv.lock`:

```powershell
cd backend
uv add "python-multipart>=0.0.17"
uv sync
```

> Si ya clonaste el repositorio con `pyproject.toml` y `uv.lock` actualizados, basta con ejecutar `uv sync`.

### Paso 2 — Verificar la cadena de migraciones Alembic

La migración `backend/alembic/versions/0003_create_chunks_and_chat_tables.py` crea las tablas `document_chunks`, `chat_conversations` y `chat_messages` a partir de `0002_create_documents_table`. Comprueba que la historia sea lineal sin levantar PostgreSQL:

```powershell
cd backend
uv run python -m alembic history
```

Salida esperada:

```text
0002_create_documents_table -> 0003_create_chunks_and_chat_tables (head), Create document_chunks (pgvector + tsvector) and chat conversation/message tables.
0001_enable_pgvector -> 0002_create_documents_table, Create unified documents table for Markdown notes and imported files.
<base> -> 0001_enable_pgvector, Enable pgvector extension in PostgreSQL.
```

### Paso 3 — Ejecutar pruebas unitarias y verificación estática (sin Docker ni LM Studio)

Todas las reglas críticas (chunking Markdown/texto plano, fusión RRF, parsers `.md`/`.txt`/`.pdf` en memoria, casos de uso de ingesta/indexación/chat y límites hexagonales) se validan de forma determinista con fakes en memoria:

```powershell
# Backend: pruebas unitarias + linter Ruff
cd backend
uv run python -m pytest -v
uv run ruff check .

# Frontend: tipado estricto TypeScript + compilación Vite
cd ..\frontend
npx tsc --noEmit
npm run build
```

### Paso 4 — Levantar el entorno completo con Docker Compose y aplicar la migración `0003`

Asegúrate de tener `.env` configurado (desde `.env.example`) y un modelo de **chat** más un modelo de **embeddings** cargados en LM Studio (o configurados en OpenAI / NVIDIA NIM).

```powershell
# Desde la raíz del repositorio
docker compose up --build -d

# Aplicar todas las migraciones hasta la 0003 (head)
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

### Paso 5 — Probar la ingesta, indexación y consulta RAG por API

1. **Importar un documento (`.md`, `.txt` o `.pdf`):**

```powershell
curl.exe -X POST "http://localhost:8000/api/v1/documents/import" `
  -F "file=@README.md" `
  -F "group_name=Documentacion" `
  -F "tags=rag,arquitectura"
```

2. **Indexar una nota existente por ID (si se creó desde el editor Markdown):**

```powershell
curl.exe -X POST "http://localhost:8000/api/v1/documents/<DOCUMENT_ID>/index?force=true"
```

3. **Realizar una consulta RAG con citas verificables:**

```powershell
curl.exe -X POST "http://localhost:8000/api/v1/chat/ask" `
  -H "Content-Type: application/json" `
  -d "{\"question\":\"¿Cómo se aplica la búsqueda híbrida en PostgreSQL?\",\"group_name\":\"Documentacion\"}"
```

4. **Verificar en la interfaz web (`http://localhost:5173`):**
   - En **Notes**, importa un archivo `.md`, `.txt` o `.pdf`, comprueba que su estado cambie a `indexed` o pulsa **Index Note** / **Reindex All**.
   - Cambia a **RAG Chat**, selecciona el alcance (*All Knowledge Base*, *By Group* o *Specific Documents*) y haz una pregunta.
   - Expande cualquiera de las citas numeradas (`[1]`, `[2]`) para inspeccionar el fragmento exacto y el puntaje RRF, y pulsa **Open Source** para saltar directamente al documento original en **Notes**.

---

## 4. Códigos de error HTTP del pipeline RAG

| Excepción de dominio | Código HTTP | Causa habitual y acción recomendada |
|---|---|---|
| `UnsupportedFileFormatError` | `415` | El archivo tiene una extensión no soportada (usar `.md`, `.txt` o `.pdf`). |
| `EmptyDocumentContentError` | `422` | El documento tiene menos de 20 caracteres no blancos (por ejemplo, un PDF escaneado solo con imágenes sin OCR). |
| `EmbeddingModelMismatchError` | `409` | Cambió el modelo o dimensión de embeddings configurado respecto a los chunks almacenados; ejecutar **Reindex All** (`POST /api/v1/documents/reindex?force=true`). |
| `ConversationNotFoundError` | `404` | El `conversation_id` solicitado no existe o fue eliminado. |
| `ProviderConnectionError` | `502` | LM Studio u otro proveedor OpenAI-compatible no está accesible en la URL configurada. |
