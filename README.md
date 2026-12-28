# Second Brain RAG

[![CI](https://github.com/Santiago1801/rag-second-brain/actions/workflows/ci.yml/badge.svg)](https://github.com/Santiago1801/rag-second-brain/actions/workflows/ci.yml)
[![Licencia: AGPL-3.0](https://img.shields.io/badge/licencia-AGPL--3.0-blue)](LICENSE)

Escribe notas en Markdown, hazles preguntas a una IA que cita sus fuentes y estúdialas con tarjetas de repaso espaciado. Todo puede funcionar en tu equipo, sin enviar tus notas a la nube.

> **In English:** a local-first second brain. Write Markdown notes, ask questions answered with citations, explore a knowledge graph, and study with SM-2 flashcards. The interface is in English; the documentation is in Spanish.

![Chat que responde con citas a las notas](docs/images/chat.png)

## Qué puedes hacer

- **Escribir y organizar notas:** editor Markdown con vista previa, categorías, etiquetas y enlaces `[[entre notas]]`. Importa `.md`, `.txt`, `.pdf` y `.docx`; exporta a Markdown o PDF.
- **Preguntar a tus notas:** cada respuesta indica de qué fragmento salió, y un aviso marca las que no citan ninguna fuente.
- **Ver cómo se relacionan:** un grafo une las notas por enlaces, etiquetas y significado parecido.
- **Estudiar:** genera cuestionarios y tarjetas desde tus notas, y las repasa con el algoritmo SM-2.
- **Elegir la IA:** LM Studio en tu equipo, OpenAI o NVIDIA NIM, con el chat y los embeddings por separado.
- **Respaldar:** guarda y restaura todo en un `.zip`.

| Notas | Grafo | Estudio |
|---|---|---|
| ![Editor de notas con vista previa](docs/images/notes.png) | ![Grafo de notas relacionadas](docs/images/graph.png) | ![Tarjetas pendientes de repaso](docs/images/learning.png) |

## Inicio rápido

Necesitas [Docker](https://docs.docker.com/get-docker/) con Compose v2 y una de estas opciones de IA:

- **Local:** [LM Studio](https://lmstudio.ai/) con un modelo de chat y uno de embeddings, y su servidor activo en el puerto `1234`.
- **En la nube:** una API key de OpenAI o NVIDIA NIM.

**1. Descarga y arranca la aplicación** (en Linux o macOS usa `cp` en lugar de `Copy-Item`):

```powershell
git clone https://github.com/Santiago1801/rag-second-brain.git
cd rag-second-brain
Copy-Item .env.example .env
docker compose up --build -d
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

**2. Conecta la IA.** Abre <http://localhost:5173>, entra a **Settings**, elige el proveedor y los modelos, y pulsa **Test Connection**.

**3. Crea una nota y pregúntale algo** en **RAG Chat**.

La API queda en <http://localhost:8000>, con su documentación interactiva en [`/docs`](http://localhost:8000/docs).

> En Linux, LM Studio debe aceptar conexiones desde Docker: activa **Serve on Local Network** en su servidor.

## Qué modelos usar

| Proveedor | Chat | Embeddings (dimensiones) |
|---|---|---|
| LM Studio | `openai/gpt-oss-20b` | `text-embedding-bge-m3` (1024) |
| OpenAI | `gpt-4o-mini` | `text-embedding-3-small` (1536) |
| NVIDIA NIM | `meta/llama-3.1-8b-instruct` | `nvidia/nv-embedqa-e5-v5` (1024) |

La combinación de LM Studio es la que se probó más a fondo con notas en español: ocupa unos 13 GB de memoria de video. Con menos memoria, usa un modelo de chat más pequeño.

**Si cambias el modelo de embeddings, pulsa Reindex all en Notes.** Los vectores de dos modelos distintos no son comparables.

## Privacidad y límites

- **Tus datos se quedan en `data/` y en tu base PostgreSQL local.** Git ignora las notas, los archivos importados, `.env` y las API keys.
- **Con OpenAI o NVIDIA NIM, parte de tus notas se envía a ese proveedor.** Con LM Studio, no sale nada de tu equipo.
- **No la expongas a internet sin protección.** El login está desactivado por defecto; antes de usar un servidor, sigue [docs/09-autenticacion.md](docs/09-autenticacion.md).
- **La IA puede equivocarse, incluso cuando cita una fuente.** Abre la cita antes de confiar en un dato importante.

Más detalles y cómo reportar una vulnerabilidad: [SECURITY.md](SECURITY.md).

## Cómo funciona

```mermaid
flowchart LR
    N[Notas y documentos] --> F[Fragmentos por sección]
    F --> DB[(PostgreSQL + pgvector)]
    P[Pregunta] --> S[Búsqueda por significado]
    P --> T[Búsqueda por palabras]
    DB --> S
    DB --> T
    S --> R[Fusión de resultados RRF]
    T --> R
    R --> M[Modelo de chat]
    M --> A[Respuesta con citas]
```

El backend usa FastAPI con arquitectura hexagonal; el frontend, React y TypeScript. No depende de LangChain ni LlamaIndex: el proyecto también sirve para aprender cómo funciona un RAG por dentro.

```text
backend/src/rag_brain/
├── domain/          reglas en Python puro, sin frameworks
├── application/     casos de uso
├── infrastructure/  PostgreSQL, IA, lectura de documentos y archivos
└── presentation/    API FastAPI
frontend/src/        un módulo por pantalla: notes, chat, graph, learning, settings
```

## Desarrollo

Las pruebas no necesitan Docker, base de datos ni modelos:

```powershell
cd backend
uv sync
uv run python -m pytest -q

cd ..\frontend
npm ci
npm test
npm run build
```

Lee [CONTRIBUTING.md](CONTRIBUTING.md) antes de proponer un cambio.

## Documentación

Las guías explican qué se construyó, por qué y cómo recrearlo desde una carpeta vacía.

| Guía | Tema |
|---|---|
| [Planeación](docs/planeacion.md) | Alcance, decisiones y fases |
| [01](docs/01-setup-inicial.md) | Creación del proyecto y Docker |
| [02](docs/02-notas-markdown-y-persistencia.md) | Notas Markdown y exportación |
| [03](docs/03-pipeline-rag-y-chat.md) | Búsqueda híbrida, chat y pruebas de calidad |
| [04](docs/04-modo-aprendizaje-y-sm2.md) | Cuestionarios, tarjetas y SM-2 |
| [05](docs/05-grafo-hibrido-red-neuronal.md) | Grafo de conocimiento |
| [06](docs/06-respaldos-y-publicacion.md) | Respaldos, proveedores de IA y publicación |
| [07](docs/07-gestion-de-categorias-grupos.md) | Categorías |
| [08](docs/08-interfaz-cristal.md) | Interfaz |
| [09](docs/09-autenticacion.md) | Login y despliegue en un servidor |

## Licencia

[GNU AGPL-3.0](LICENSE). Puedes usar, modificar y compartir el proyecto; si distribuyes una versión modificada o la ofreces por red, debes compartir su código bajo la misma licencia. Se eligió por compatibilidad con [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright), que lee los PDF. La fuente Inter conserva su propia licencia OFL.
