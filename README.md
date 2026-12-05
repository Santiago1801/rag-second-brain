# Segundo Cerebro RAG para Aprendizaje

Aplicación web local-first y open-source que combina un **segundo cerebro** (notas Markdown, importación de documentos, chat RAG con citas y grafo híbrido) con un **modo de aprendizaje activo** (cuestionarios y tarjetas de estudio con algoritmo de repaso espaciado SM-2).

Soporta modelos locales mediante **LM Studio**, además de **OpenAI** y **NVIDIA NIM**, sin depender de frameworks RAG como LangChain o LlamaIndex.

---

## Inicio rápido (Docker Compose)

```powershell
# 1. Crear archivo de entorno local desde la plantilla
Copy-Item .env.example .env

# 2. Levantar PostgreSQL (pgvector), backend FastAPI y frontend Vite
docker compose up --build

# 3. En otra terminal, aplicar migraciones para habilitar pgvector
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

Servicios disponibles tras el arranque:

| Servicio | URL | Propósito |
|---|---|---|
| **Frontend (React + Vite)** | `http://localhost:5173` | Interfaz web (editor Markdown guiado, importación de archivos, chat RAG con citas, grafo híbrido de conocimiento, modo aprendizaje activo SM-2 y panel de estado) |
| **Backend API (FastAPI)** | `http://localhost:8000` | Endpoints REST (`/api/v1/health`, `/api/v1/notes`, `/api/v1/documents`, `/api/v1/chat`, `/api/v1/learning`, `/api/v1/graph`) |
| **Documentación OpenAPI** | `http://localhost:8000/docs` | Explorador interactivo Swagger |
| **PostgreSQL 16 + pgvector** | `localhost:5432` | Base relacional, full-text (`tsvector`) y vectorial |

> Si usas **LM Studio** en tu equipo host mientras el backend corre en Docker, mantén `http://host.docker.internal:1234/v1` en `.env`. Si ejecutas el backend de forma nativa fuera de Docker, usa `http://localhost:1234/v1`.

---

## Verificación local (sin Docker)

```powershell
# Backend: instalar dependencias, ejecutar pruebas unitarias y linter
cd backend
uv sync
uv run python -m pytest -v
uv run ruff check .

# Frontend: instalar dependencias, validar tipos estrictos y compilar
cd ..\frontend
npm install
npx tsc --noEmit
npm run build
```

---

## Índice de documentación

| Documento | Contenido |
|---|---|
| [docs/planeacion.md](docs/planeacion.md) | Alcance, arquitectura, decisiones de stack y hoja de ruta por fases. |
| [docs/01-setup-inicial.md](docs/01-setup-inicial.md) | Guía paso a paso reproducible desde cero para crear, configurar y verificar el monorepo. |
| [docs/02-notas-markdown-y-persistencia.md](docs/02-notas-markdown-y-persistencia.md) | Persistencia de documentos (`documents`), CRUD de notas `.md` con frontmatter y editor Markdown guiado. |
| [docs/03-pipeline-rag-y-chat.md](docs/03-pipeline-rag-y-chat.md) | Ingesta `.md`/`.txt`/`.pdf`, chunking Markdown, búsqueda híbrida `pgvector` + `tsvector` (RRF) y chat RAG con citas. |
| [docs/04-modo-aprendizaje-y-sm2.md](docs/04-modo-aprendizaje-y-sm2.md) | Modo aprendizaje activo: cuestionarios validados (JSON + Pydantic), flashcards editables, mazos y repaso espaciado **SM-2**. |
| [docs/05-grafo-hibrido-red-neuronal.md](docs/05-grafo-hibrido-red-neuronal.md) | Grafo híbrido de conocimiento ("Vista Red Neuronal"): centroides L2, caché semántica en PostgreSQL, Canvas `react-force-graph-2d` y estudio por clústeres. |
| [AGENTS.md](AGENTS.md) | Reglas de Arquitectura Hexagonal, principios SOLID y contrato de desarrollo. |
