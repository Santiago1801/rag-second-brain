# Segundo Cerebro RAG para Aprendizaje

Aplicación web **local-first** y **open-source** que combina un **segundo cerebro** (editor Markdown guiado, importación de documentos, chat RAG con citas verificables y grafo híbrido de conocimiento) con un **modo de aprendizaje activo** (cuestionarios validados y flashcards con repaso espaciado **SM-2** estilo Anki).

Soporta IA 100 % local mediante **LM Studio**, además de **OpenAI** y **NVIDIA NIM**, usando el SDK oficial `openai` y Pydantic sin frameworks RAG como LangChain o LlamaIndex.

---

## Características principales

- **Editor Markdown y Gestor de Documentos:** notas locales `.md` con frontmatter YAML en `data/notes/`, barra de formato guiada, vista previa en vivo con enlaces entre secciones, exportación de cada documento a Markdown o PDF, grupos, etiquetas y detección de cambios por hash.
- **Importación multiformato:** ingesta de `.md`, `.txt`, `.pdf` (`pymupdf`) y `.docx` (`python-docx`) con chunking consciente de estructura e indexación incremental.
- **Chat RAG híbrido con citas:** combina búsqueda semántica (`pgvector`) y léxica (`tsvector` + índice GIN) mediante Reciprocal Rank Fusion (RRF), con alcance global o filtrado por grupos/documentos e historial local.
- **Vista Red Neuronal (Grafo Híbrido):** visualización interactiva en Canvas (`react-force-graph-2d`) que diferencia enlaces explícitos (`[[wikilinks]]`, etiquetas compartidas, grupo) en línea sólida y enlaces semánticos en línea punteada con umbral configurable.
- **Modo Aprendizaje Activo (SM-2):** generación estructurada en JSON validada con Pydantic (con reintentos de reparación para modelos locales) de cuestionarios interactivos y flashcards editables organizadas en mazos con programación **SM-2**.
- **Configuración de IA en la UI y Respaldos `.zip`:** cambio dinámico entre LM Studio, OpenAI y NVIDIA NIM (con Chat y Embeddings desacoplados) guardado en `data/settings.json` (ignorado por Git), y exportación/restauración manual en `.zip` con reindexación automática.

---

## Arquitectura Hexagonal

El backend sigue **Arquitectura Hexagonal / Clean Architecture** con validación automática de fronteras mediante pruebas AST (`test_architecture_boundaries.py`):

```text
frontend/src/  (React 18 + TypeScript strict + Vite)
   │  REST API (/api/v1/*)
   ▼
backend/src/rag_brain/
├── presentation/   (routers FastAPI, DTOs Pydantic, inyección de dependencias)
├── application/    (casos de uso: notes, ingestion, chat, learning, graph, backup, settings)
├── domain/         (Python puro: entidades, SM-2, chunking, RRF, grafo, puertos Protocol)
└── infrastructure/ (PostgreSQL + pgvector/tsvector, OpenAI SDK, parsers, filesystem data/)
```

---

## Inicio rápido (Docker Compose)

Requisitos previos: **Docker Desktop** (o Docker Engine + Compose v2) y, si deseas ejecución 100 % local, **LM Studio** con un modelo de chat y un modelo de embeddings cargados en su servidor local (`puerto 1234`).

```powershell
# 1. Crear archivo de variables de entorno local desde la plantilla
Copy-Item .env.example .env

# 2. Construir y levantar PostgreSQL (pgvector), backend FastAPI y frontend Vite
docker compose up --build -d

# 3. Aplicar migraciones Alembic (habilita pgvector y crea todas las tablas)
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

Servicios disponibles tras el arranque:

| Servicio | URL | Propósito |
|---|---|---|
| **Frontend (React + Vite)** | `http://localhost:5173` | Notas, Chat RAG, Grafo Híbrido, Modo Aprendizaje SM-2 y Configuración/Respaldos |
| **Backend API (FastAPI)** | `http://localhost:8000` | Endpoints REST (`/api/v1/health`, `/notes`, `/documents`, `/chat`, `/learning`, `/graph`, `/backup`, `/settings/ai`) |
| **Documentación OpenAPI** | `http://localhost:8000/docs` | Explorador interactivo Swagger |
| **PostgreSQL 16 + pgvector** | `localhost:5432` | Almacenamiento transaccional, full-text (`tsvector`) y vectorial (`pgvector`) |

---

## Proveedores de IA soportados

Puedes elegir el proveedor desde `.env` o directamente desde **Settings & Status → AI Provider Configuration** (con presets de un clic y botón **Test Connection**):

| Proveedor | Base URL | Modelo de Chat sugerido | Modelo de Embeddings sugerido (dim.) | API Key |
|---|---|---|---|---|
| **LM Studio (Docker)** | `http://host.docker.internal:1234/v1` | Modelo cargado localmente | `text-embedding-nomic-embed-text-v1.5` (`768`) | `lm-studio` (no requiere clave real) |
| **LM Studio (Local)** | `http://localhost:1234/v1` | Modelo cargado localmente | `text-embedding-nomic-embed-text-v1.5` (`768`) | `lm-studio` (no requiere clave real) |
| **OpenAI** | `https://api.openai.com/v1` | `gpt-4o-mini` | `text-embedding-3-small` (`1536`) | Clave `sk-...` (solo local) |
| **NVIDIA NIM** | `https://integrate.api.nvidia.com/v1` | `meta/llama-3.1-8b-instruct` | `nvidia/nv-embedqa-e5-v5` (`1024`) | Clave `nvapi-...` (solo local) |

> Chat y Embeddings están **desacoplados**: puedes combinar, por ejemplo, chat en OpenAI o NVIDIA NIM con embeddings locales en LM Studio. Si cambias el modelo o dimensión de embeddings, ejecuta **Reindex All** desde la vista de notas.

---

## Verificación local y pruebas (sin Docker)

Todas las pruebas unitarias del núcleo corren de forma determinista sin levantar PostgreSQL ni LM Studio:

```powershell
# Backend: instalar dependencias, ejecutar pruebas unitarias, linter y verificar migraciones
cd backend
uv sync
uv run python -m pytest -v
uv run ruff check .
uv run python -m alembic history

# Frontend: instalar dependencias, validar TypeScript estricto y compilar bundle de producción
cd ..\frontend
npm install
npx tsc --noEmit
npm run build
```

---

## Seguridad y privacidad local

- Tus archivos personales viven en `data/notes/` y `data/imports/`, y la configuración de proveedores desde la UI en `data/settings.json`.
- `.env` y todo el contenido de `data/*` (excepto `.gitkeep`) están excluidos en `.gitignore`.
- Los respaldos manuales `.zip` incluyen tus notas, archivos importados y tablas lógicas de PostgreSQL, pero **nunca** exportan `.env`, `data/settings.json` ni claves API.
- Si vas a desplegar la app en un servidor, activa el login con `AUTH_ENABLED`, `AUTH_USERNAME` y `AUTH_PASSWORD` en `.env` y usa HTTPS: ver [docs/09-autenticacion.md](docs/09-autenticacion.md).

---

## Documentación educativa (reproducible desde cero)

Este repositorio documenta paso a paso cada fase para poder reconstruir el proyecto completo desde una carpeta vacía:

| Documento | Contenido |
|---|---|
| [docs/planeacion.md](docs/planeacion.md) | Alcance, decisiones de arquitectura, stack y hoja de ruta por fases. |
| [docs/01-setup-inicial.md](docs/01-setup-inicial.md) | Creación inicial del monorepo, Docker Compose (`pgvector`), FastAPI hexagonal y React + Vite. |
| [docs/02-notas-markdown-y-persistencia.md](docs/02-notas-markdown-y-persistencia.md) | Persistencia en PostgreSQL (`documents`), CRUD de notas `.md` con frontmatter y editor guiado. |
| [docs/03-pipeline-rag-y-chat.md](docs/03-pipeline-rag-y-chat.md) | Ingesta de archivos, chunking Markdown, búsqueda híbrida `pgvector` + `tsvector` (RRF) y chat RAG con citas. |
| [docs/04-modo-aprendizaje-y-sm2.md](docs/04-modo-aprendizaje-y-sm2.md) | Modo aprendizaje activo: cuestionarios validados (JSON + Pydantic), flashcards editables, mazos y algoritmo **SM-2**. |
| [docs/05-grafo-hibrido-red-neuronal.md](docs/05-grafo-hibrido-red-neuronal.md) | Grafo híbrido ("Vista Red Neuronal"): centroides L2, caché semántica en PostgreSQL, Canvas `react-force-graph-2d` y estudio por clústeres. |
| [docs/06-respaldos-y-publicacion.md](docs/06-respaldos-y-publicacion.md) | Parser `.docx` (OCP), respaldos manuales `.zip` con protección *Zip Slip*, configuración dinámica de IA (LM Studio / OpenAI / NVIDIA NIM) y checklist open-source. |
| [docs/08-interfaz-cristal.md](docs/08-interfaz-cristal.md) | Interfaz "Cristal": tokens CSS, fondo de estrellas, navegación, pantallas de estudio sin distracciones y estructura del frontend. |
| [docs/09-autenticacion.md](docs/09-autenticacion.md) | Login opcional de un único usuario desde `.env` y despliegue en un servidor con HTTPS. |
| [AGENTS.md](AGENTS.md) | Contrato de Arquitectura Hexagonal, principios SOLID y reglas de calidad del proyecto. |
