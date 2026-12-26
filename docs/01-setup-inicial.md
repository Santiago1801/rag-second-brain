# 01 — Setup Inicial del Monorepo y Base Hexagonal

Este documento explica **qué se construyó**, **por qué se tomaron estas decisiones técnicas** y **cómo recrear el entorno completo desde una carpeta vacía** para la Fase 1 (Iteración 1) del proyecto.

Para consultar el alcance completo y la hoja de ruta por fases, revisa [docs/planeacion.md](planeacion.md). Para conocer las reglas arquitectónicas y de calidad obligatorias, consulta [AGENTS.md](../AGENTS.md).

---

## 1. Qué se construyó

Se creó la base ejecutable del monorepo con tres servicios coordinados por Docker Compose, un backend Python en **Arquitectura Hexagonal** con adaptador **OpenAI-compatible** desacoplado (chat vs embeddings) y un frontend React + TypeScript en modo estricto con panel de verificación del sistema.

### Mapa de carpetas del monorepo

```text
rga-aprendizaje/
├── .env.example                    # Plantilla de variables de entorno (sin secretos)
├── .gitignore                      # Excluye .env, data/*, .venv/, node_modules/, dist/
├── AGENTS.md                       # Contrato arquitectónico y reglas de desarrollo
├── README.md                       # Resumen e inicio rápido
├── docker-compose.yml              # Orquestación de PostgreSQL+pgvector, backend y frontend
├── data/                           # Almacenamiento local de documentos (ignorado por Git)
│   ├── notes/.gitkeep              # Notas Markdown creadas desde la app
│   └── imports/.gitkeep            # Documentos importados (.md, .txt, .pdf, .docx)
├── docs/
│   ├── planeacion.md               # Alcance, stack y hoja de ruta
│   └── 01-setup-inicial.md         # Esta guía paso a paso
├── backend/
│   ├── Dockerfile                  # Imagen Python 3.12 + uv
│   ├── pyproject.toml              # Dependencias PEP 621, pytest y ruff
│   ├── alembic.ini                 # Configuración de migraciones
│   ├── alembic/
│   │   ├── env.py                  # Lee DATABASE_URL del entorno
│   │   └── versions/
│   │       └── 0001_enable_pgvector.py
│   ├── src/rag_brain/
│   │   ├── domain/                 # Python puro: entidades, excepciones y puertos Protocol
│   │   │   ├── entities/           # ai_config.py, health.py
│   │   │   ├── ports/              # ai_ports.py, health_port.py
│   │   │   └── exceptions.py
│   │   ├── application/            # Casos de uso independientes de frameworks
│   │   │   └── use_cases/          # check_system_health.py, check_ai_provider.py
│   │   ├── infrastructure/         # Adaptadores concretos (Settings, Postgres, OpenAI SDK)
│   │   │   ├── config/settings.py
│   │   │   ├── db/postgres_health.py
│   │   │   └── ai/openai_compatible_adapter.py
│   │   └── presentation/           # FastAPI: main.py, dependencies.py, schemas, routers
│   └── tests/unit/                 # Pruebas puras sin PostgreSQL ni LM Studio
└── frontend/
    ├── Dockerfile                  # Imagen Node 22 + Vite
    ├── package.json
    ├── tsconfig.json               # strict: true
    ├── vite.config.ts
    └── src/
        ├── shared/                 # Cliente HTTP tipado y tipos compartidos
        ├── settings/               # Servicio, hook y componente presentacional de estado
        ├── notes/                  # Placeholder modular para Fase 1 (editor/importación)
        ├── chat/                   # Placeholder modular para Fase 1 (chat RAG)
        ├── graph/                  # Placeholder modular para Fase 3 (grafo híbrido)
        └── learning/               # Placeholder modular para Fase 2 (cuestionarios/SM-2)
```

---

## 2. Por qué se diseñó así

### Regla de dependencias (Arquitectura Hexagonal)

Todas las dependencias del backend apuntan **hacia el núcleo (`domain/`)**:

```text
presentation (FastAPI, Pydantic HTTP DTOs, dependencies.py)
      │
      ▼
application  (CheckSystemHealthUseCase, CheckAIProviderUseCase)
      │
      ▼
domain       (entidades inmutables, excepciones, puertos typing.Protocol)
      ▲
      │ (implementa los puertos)
infrastructure (pydantic-settings, SQLAlchemy/psycopg, SDK oficial openai)
```

Esta regla se valida automáticamente en cada ejecución de pruebas mediante un test de AST (`backend/tests/unit/test_architecture_boundaries.py`).

### Tabla de decisiones y alternativas descartadas

| Decisión | Principio / Motivo | Alternativa descartada |
|---|---|---|
| **Arquitectura Hexagonal** con `domain/` en Python puro | Permite probar reglas de negocio sin levantar FastAPI, PostgreSQL ni LM Studio, y cambiar de proveedor o motor sin reescribir casos de uso (DIP/OCP). | Estructura plana por carpetas técnicas (`models/`, `views/`, `services/`) donde los modelos ORM y clientes HTTP contaminan la lógica de dominio. |
| **Puertos separados `ChatModelPort` y `EmbeddingPort`** | Principio de Segregación de Interfaces (ISP): el modelo conversacional y el modelo de embeddings cambian a distinto ritmo; validar dimensiones de embeddings protege el índice vectorial. | Un único `AIProviderClient` monolítico que acopla chat y embeddings al mismo modelo/endpoint. |
| **SDK oficial `openai` sin frameworks RAG** | LM Studio, OpenAI y NVIDIA NIM implementan la misma API OpenAI-compatible; controlar directamente prompts, citas y validación JSON evita capas opacas y mantiene dependencias ligeras. | LangChain o LlamaIndex (prohibidos en `AGENTS.md` por exceso de abstracción y fricción con modelos locales). |
| **`uv` + `pyproject.toml` (PEP 621) + Alembic** | Resolución determinista y rápida de entornos Python, configuración unificada de `pytest` y `ruff`, y migraciones versionadas desde el día 1 (`0001_enable_pgvector.py`). | `requirements.txt` manual sin lockfile ni control de versiones de esquema SQL. |
| **PostgreSQL 16 + `pgvector` en Docker Compose** | Un solo motor transaccional para datos relacionales, búsqueda full-text (`tsvector`) y vectores (`pgvector`), reproducible en un comando sin compilar extensiones en el host. | SQLite + ChromaDB separados (doble almacenamiento, problemas de sincronización y concurrencia durante indexación). |
| **`host.docker.internal:1234/v1` + `extra_hosts`** | Cuando el backend corre en Docker y LM Studio corre en la máquina host, `localhost` dentro del contenedor apunta al propio contenedor. `host.docker.internal` resuelve hacia el host en Windows, macOS y Linux (`host-gateway`). | Hardcodear `http://localhost:1234/v1` (causa `Connection refused` dentro de Docker). |
| **Frontend modular con TypeScript `strict: true`** | Separar `shared/api/client.ts`, `settings/services/`, `settings/hooks/` y componentes presentacionales puros (`SystemStatusPanel`) evita `fetch` dispersos en la UI y detecta errores de contrato en compilación. | Componentes que llaman `fetch` directamente con URLs fijas y tipos `any`. |

---

## 3. Guía paso a paso desde una carpeta vacía

### Prerrequisitos

- **Git** 2.40+
- **uv** (gestor de proyectos y entornos Python) y Python 3.12+
- **Node.js** 20+ y **npm** 10+
- **Docker Desktop** (o Docker Engine + Compose v2)
- *(Opcional para pruebas de IA local)* **LM Studio** con servidor local activo en el puerto `1234`

---

### Paso 1 — Crear el repositorio, `.gitignore` y `.env.example`

```powershell
# 1. Crear carpeta del proyecto e inicializar Git en la rama main
mkdir rga-aprendizaje
cd rga-aprendizaje
git init -b main

# 2. Crear carpetas de almacenamiento local (versionando solo los .gitkeep)
mkdir data\notes, data\imports, docs
New-Item -ItemType File -Path data\notes\.gitkeep, data\imports\.gitkeep | Out-Null
```

Configura `.gitignore` para excluir secretos (`.env`, `.env.*` salvo `!.env.example`), entornos locales (`.venv/`, `node_modules/`, `frontend/dist/`) y cualquier archivo dentro de `data/notes/` o `data/imports/` conservando únicamente los `.gitkeep`:

```gitignore
.env
.env.*
!.env.example

data/*
!data/notes/
data/notes/*
!data/notes/.gitkeep
!data/imports/
data/imports/*
!data/imports/.gitkeep
```

Crea `.env.example` con las variables documentadas del sistema:

| Variable | Valor por defecto (Docker) | Uso |
|---|---|---|
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `rag_brain` / `rag_user` / `change_me_local` | Credenciales locales de PostgreSQL en Docker Compose. |
| `DATABASE_URL` | `postgresql+psycopg://...@db:5432/rag_brain` | Cadena SQLAlchemy + psycopg (`@localhost:5432` si ejecutas backend nativo). |
| `AI_PROVIDER` | `lmstudio` | Proveedor activo (`lmstudio`, `openai` o `nvidia`). |
| `AI_CHAT_BASE_URL` / `AI_CHAT_API_KEY` / `AI_CHAT_MODEL` | `http://host.docker.internal:1234/v1` / `lm-studio` / `local-model` | Configuración del modelo conversacional (usar `http://localhost:1234/v1` en ejecución nativa). |
| `AI_EMBEDDING_BASE_URL` / `AI_EMBEDDING_API_KEY` / `AI_EMBEDDING_MODEL` / `AI_EMBEDDING_DIMENSIONS` | `http://host.docker.internal:1234/v1` / `lm-studio` / `text-embedding-nomic-embed-text-v1.5` / `768` | Configuración desacoplada del modelo de embeddings y su dimensión esperada. |
| `DATA_DIR` | `/app/data` | Carpeta raíz de notas e importaciones (`../data` en ejecución nativa desde `backend/`). |
| `CORS_ORIGINS` | `http://localhost:5173` | Orígenes permitidos por FastAPI separados por coma. |
| `AUTH_ENABLED` / `AUTH_USERNAME` / `AUTH_PASSWORD` | `false` / vacío / vacío | Login opcional de un único usuario para desplegar en un servidor. Ver [09-autenticacion.md](09-autenticacion.md). |
| `VITE_API_BASE_URL` | `http://localhost:8000` | URL base que consume el cliente HTTP del frontend. |

---

### Paso 2 — Crear el backend Python/FastAPI con `uv` y Alembic

Desde la raíz del proyecto, si construyes `backend/` desde cero:

```powershell
# 1. Inicializar proyecto Python con estructura src/
mkdir backend
cd backend
uv init --package --name rag-brain-backend --python 3.12

# 2. Instalar dependencias principales
uv add fastapi "uvicorn[standard]" pydantic pydantic-settings openai sqlalchemy "psycopg[binary]" pgvector alembic pymupdf python-docx

# 3. Instalar dependencias de desarrollo (pruebas y linter)
uv add --group dev pytest httpx ruff

# 4. Inicializar Alembic para migraciones de base de datos
uv run python -m alembic init alembic
```

#### Para qué sirve cada dependencia del backend

| Paquete | Rol en el proyecto |
|---|---|
| `fastapi` | Framework HTTP para exponer la API REST y documentación OpenAPI automática. |
| `uvicorn[standard]` | Servidor ASGI para ejecutar FastAPI en desarrollo y contenedores. |
| `pydantic` | Validación estricta de DTOs HTTP y salidas estructuradas (cuestionarios/flashcards). |
| `pydantic-settings` | Lectura tipada de variables de entorno y archivos `.env` en `infrastructure/config/`. |
| `openai` | Cliente oficial OpenAI-compatible usado para LM Studio, OpenAI y NVIDIA NIM. |
| `sqlalchemy` | Motor de conexión y capa de acceso SQL para PostgreSQL. |
| `psycopg[binary]` | Driver PostgreSQL v3 de alto rendimiento para Python. |
| `pgvector` | Soporte de tipos y operaciones vectoriales en SQLAlchemy/PostgreSQL. |
| `alembic` | Migraciones incrementales del esquema de base de datos (iniciando con `CREATE EXTENSION IF NOT EXISTS vector;`). |
| `pymupdf` | Extracción rápida de texto limpio desde archivos `.pdf` (Fase 1). |
| `python-docx` | Extracción de texto desde archivos `.docx` (Fase 4). |
| `pytest` *(dev)* | Ejecución de pruebas unitarias del núcleo hexagonal. |
| `httpx` *(dev)* | Cliente HTTP requerido por `fastapi.testclient.TestClient`. |
| `ruff` *(dev)* | Linter y verificador de estilo rápido para Python. |

#### Configurar Alembic y las capas hexagonales

1. Edita `backend/alembic/env.py` para leer `DATABASE_URL` desde variables de entorno cuando esté presente.
2. Crea la migración inicial `backend/alembic/versions/0001_enable_pgvector.py` ejecutando `CREATE EXTENSION IF NOT EXISTS vector;` en `upgrade()` y `DROP EXTENSION IF EXISTS vector;` en `downgrade()`.
3. Organiza el paquete `backend/src/rag_brain/` en las 4 capas:
   - `domain/`: `exceptions.py`, `entities/ai_config.py`, `entities/health.py`, `ports/ai_ports.py`, `ports/health_port.py`.
   - `application/use_cases/`: `check_system_health.py` y `check_ai_provider.py`.
   - `infrastructure/`: `config/settings.py`, `db/postgres_health.py`, `ai/openai_compatible_adapter.py`.
   - `presentation/`: `dependencies.py` (raíz de composición), `schemas/health.py`, `routers/health.py` (`GET /api/v1/health` y `GET /api/v1/health/ai`), y `main.py` (`create_app()` con CORS y mapeo de excepciones de dominio a códigos HTTP).
4. Si clonaste este repositorio directamente, basta con sincronizar el entorno virtual:

```powershell
cd backend
uv sync
```

---

### Paso 3 — Crear el frontend React + TypeScript con Vite

Desde la raíz del proyecto, para generarlo desde cero:

```powershell
# 1. Crear proyecto React + TypeScript con Vite
npm create vite@latest frontend -- --template react-ts

# 2. Instalar dependencias
cd frontend
npm install
```

#### Para qué sirve cada dependencia del frontend

| Paquete | Rol en el proyecto |
|---|---|
| `react` / `react-dom` | Librería de interfaz de usuario basada en componentes. |
| `typescript` | Compilador con verificación estricta de tipos (`strict: true`). |
| `vite` / `@vitejs/plugin-react` | Servidor de desarrollo rápido con HMR y empaquetador de producción. |
| `@types/react` / `@types/react-dom` | Definiciones de tipos TypeScript para React. |

#### Estructura modular aplicada en `frontend/src/`

- `shared/types/health.ts` y `shared/api/client.ts`: contratos TypeScript estrictos y cliente HTTP centralizado que lee `import.meta.env.VITE_API_BASE_URL`.
- `settings/services/healthService.ts`: llamadas tipadas a `/api/v1/health` y `/api/v1/health/ai`.
- `settings/hooks/useSystemStatus.ts`: maneja el ciclo de carga, errores, cancelación con `AbortController` y refresco manual.
- `settings/components/SystemStatusPanel.tsx`: componente presentacional puro (recibe todo por props; no llama a `fetch`).
- `notes/`, `chat/`, `graph/`, `learning/`: placeholders limpios para las siguientes iteraciones.

---

### Paso 4 — Configurar Docker Compose y archivo `.env`

1. Crea `docker-compose.yml` en la raíz con tres servicios:
   - `db`: imagen `pgvector/pgvector:pg16`, volumen persistente `postgres_data` y `healthcheck` con `pg_isready`.
   - `backend`: construye `./backend`, espera a que `db` esté `service_healthy`, monta `./data:/app/data` y declara `extra_hosts: ["host.docker.internal:host-gateway"]`.
   - `frontend`: construye `./frontend`, expone el puerto `5173` y recibe `VITE_API_BASE_URL`.
   - **Puertos solo en `127.0.0.1`:** publica cada puerto como `"127.0.0.1:8000:8000"` (igual para `5432` y `5173`). La autenticación viene desactivada (ver [09-autenticacion.md](09-autenticacion.md)); si publicas `"8000:8000"`, Docker escucha en todas las interfaces y cualquier equipo de tu red Wi-Fi podría leer tus notas, restaurar un respaldo encima de tus datos o cambiar la configuración de IA. Verifica con `docker compose ps`: la columna de puertos debe mostrar `127.0.0.1:8000->8000/tcp`.
2. Crea tu archivo local `.env` a partir de la plantilla (nunca lo subas a Git):

```powershell
Copy-Item .env.example .env
```

---

## 4. Cómo ejecutar y verificar que todo funciona

### A. Verificación unitaria sin Docker, PostgreSQL ni LM Studio

**Backend (pruebas unitarias + verificación de arquitectura AST + linter):**

```powershell
cd backend
uv run python -m pytest -v
uv run ruff check .
```

> **Nota para Windows:** Se recomienda `uv run python -m pytest` (en lugar de invocar directamente el ejecutable `.venv\Scripts\pytest.exe`) porque políticas de seguridad como *Windows Smart App Control* pueden bloquear stubs `.exe` locales no firmados, mientras que el intérprete `python.exe` funciona sin restricciones.

**Frontend (verificación estricta de TypeScript y build de producción):**

```powershell
cd frontend
npx tsc --noEmit
npm run build
```

### B. Ejecución completa con Docker Compose

1. *(Opcional)* Abre **LM Studio**, carga un modelo de chat y un modelo de embeddings, e inicia el **Local Server** en el puerto `1234` (habilitando acceso de red local si es necesario en tu equipo).
2. Levanta todos los contenedores desde la raíz del proyecto:

```powershell
docker compose up --build
```

3. En otra terminal, ejecuta la migración inicial de Alembic para habilitar `pgvector`:

```powershell
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

4. Verifica los endpoints HTTP del backend:

```powershell
# Estado del backend y PostgreSQL + pgvector
Invoke-RestMethod http://localhost:8000/api/v1/health

# Estado de conectividad con LM Studio / proveedor configurado
Invoke-RestMethod http://localhost:8000/api/v1/health/ai
```

5. Abre las interfaces en el navegador:
   - **Aplicación web:** `http://localhost:5173` (pestaña *Settings & Status* muestra el estado en vivo de PostgreSQL, `pgvector` y modelos detectados).
   - **Documentación OpenAPI (Swagger):** `http://localhost:8000/docs`.

---

## 5. Checklist de verificación

- [ ] `git status` no muestra archivos `.env` ni contenido personal dentro de `data/`.
- [ ] `backend/tests/unit/test_architecture_boundaries.py` confirma que `domain/` tiene cero imports de infraestructura o frameworks.
- [ ] `uv run python -m pytest -v` y `uv run ruff check .` finalizan con código de salida `0`.
- [ ] `npx tsc --noEmit` y `npm run build` en `frontend/` finalizan sin errores.
- [ ] `docker compose up --build` levanta `db`, `backend` y `frontend`, y `GET /api/v1/health` devuelve `"status": "ok"` tras aplicar la migración `0001_enable_pgvector`.

---

## Siguiente paso

Con la base del monorepo, PostgreSQL + `pgvector` y el adaptador OpenAI-compatible verificados, la siguiente iteración de la **Fase 1** implementará:
1. Persistencia y gestión de notas Markdown en `data/notes/` + importación de `.md`, `.txt` y `.pdf`.
2. Pipeline de chunking consciente de estructura e indexación híbrida (`pgvector` + `tsvector`).
3. Primer flujo de Chat RAG con citas verificables a las notas fuente.
