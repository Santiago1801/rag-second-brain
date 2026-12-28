# 05 — Grafo Híbrido de Conocimiento ("Vista Red Neuronal")

Esta guía documenta la **Fase 3** del proyecto: la visualización interactiva de conocimiento que combina **enlaces explícitos** (`[[nota]]`, etiquetas compartidas y grupo opcional) con **enlaces semánticos** calculados a partir de los embeddings de cada documento, renderizados en HTML5 Canvas con `react-force-graph-2d` e integrados con el editor de notas y el modo de aprendizaje activo por clústeres.

Para consultar el alcance global y la hoja de ruta, revisa [docs/planeacion.md](planeacion.md). Para las fases anteriores, consulta [docs/01-setup-inicial.md](01-setup-inicial.md), [docs/02-notas-markdown-y-persistencia.md](02-notas-markdown-y-persistencia.md), [docs/03-pipeline-rag-y-chat.md](03-pipeline-rag-y-chat.md) y [docs/04-modo-aprendizaje-y-sm2.md](04-modo-aprendizaje-y-sm2.md).

---

## 1. Qué se construyó

Se implementó un grafo híbrido de extremo a extremo respetando la **Arquitectura Hexagonal** (cálculo de centroides, similitud coseno y ensamblado del grafo 100 % en Python estándar dentro de `domain/`) y la separación presentacional/estado en React + TypeScript.

| Capa | Archivos creados / actualizados | Responsabilidad |
|---|---|---|
| **Backend — Dominio** (`domain/`) | `entities/graph.py`, `services/graph_builder.py`, `ports/graph_ports.py` | Enum `EdgeKind`, dataclasses inmutables (`GraphNode`, `GraphEdge`, `DocumentVectorProfile`, `KnowledgeGraph`, `GraphRebuildResult`), funciones puras (`compute_document_centroid`, `cosine_similarity`, `build_explicit_edges`, `build_semantic_edges`, `assemble_knowledge_graph`) y puertos segregados (`DocumentVectorReadPort`, `SemanticEdgeCachePort`). |
| **Backend — Aplicación** (`application/`) | `use_cases/graph.py` | `RebuildSemanticGraphCacheUseCase` (recalcula centroides y guarda caché semántica desde piso `0.45`) y `GetKnowledgeGraphUseCase` (ensambla enlaces explícitos + semánticos con auto-reconstrucción perezosa la primera vez que existen >= 2 documentos indexados). |
| **Backend — Infraestructura** (`infrastructure/`) | `db/models.py`, `db/postgres_graph_repository.py`, `alembic/versions/0005_create_graph_semantic_edges.py` | Tabla `graph_semantic_edges` con restricción única por par `(source_document_id, target_document_id)` e índices en `similarity`, `source_document_id` y `target_document_id`, más lectura segura de embeddings `pgvector`. |
| **Backend — Presentación** (`presentation/`) | `schemas/graph.py`, `routers/graph.py`, `dependencies.py`, `main.py` | Endpoints `GET /api/v1/graph` (con filtros y umbral dinámico) y `POST /api/v1/graph/rebuild`, DTOs Pydantic v2 e inyección de dependencias. |
| **Backend — Pruebas** (`tests/unit/`) | `test_graph_builder.py`, `test_graph_use_cases.py` | Pruebas unitarias deterministas sin PostgreSQL ni LM Studio sobre centroides L2, resolución de `[[wikilinks]]`, etiquetas compartidas, poda de aristas colgantes, caché perezosa y contrato OpenAPI. |
| **Frontend — Graph** (`frontend/src/`) | `shared/types/graph.ts`, `graph/services/graphService.ts`, `graph/utils/groupColors.ts`, `graph/hooks/useKnowledgeGraph.ts`, `graph/components/*` (`GraphControlsBar`, `NeuralGraphCanvas`, `GraphNodeInspector`), `graph/GraphWorkspace.tsx`, `App.tsx`, `learning/LearningWorkspace.tsx`, `learning/hooks/useLearning.ts`, `styles.css` | Barra de filtros con slider de umbral semántico (`0.45`–`0.95`), Canvas interactivo con líneas sólidas (explícitas) vs. punteadas (semánticas), inspector lateral con conexiones navegables y botones **Open Note**, **Study This Note** y **Study This Cluster** que precargan el Modo Aprendizaje. |

---

## 2. Por qué se diseñó así

### Flujo de datos del grafo híbrido

```text
[1. Recálculo de caché semántica: POST /api/v1/graph/rebuild]
document_chunks (pgvector)
  └── DocumentVectorReadPort ──▶ compute_document_centroid() [promedio + normalización L2]
        └── build_semantic_edges(threshold=0.45, max_neighbors_per_node=8)
              └── SemanticEdgeCachePort ──▶ tabla graph_semantic_edges

[2. Consulta interactiva: GET /api/v1/graph?semantic_threshold=0.60&group=...&search=...]
NoteRepositoryPort.list_all()
  ├── build_explicit_edges()        [ [[wikilinks]] + #tags compartidos + grupo opcional ]
  ├── SemanticEdgeCachePort         [ WHERE similarity >= semantic_threshold (con lazy rebuild si está vacía) ]
  └── assemble_knowledge_graph()    [ filtra nodos, poda aristas huérfanas, calcula connection_count ]
        └── NeuralGraphCanvas (react-force-graph-2d) + GraphNodeInspector
              ├── Open Note          ──▶ NotesWorkspace (abre el documento)
              ├── Study This Note    ──▶ LearningWorkspace (scope: [node.id])
              └── Study This Cluster ──▶ LearningWorkspace (scope: [node.id, ...vecinos])
```

### Decisiones técnicas y alternativas descartadas

| Decisión | Principio / Motivo | Alternativa descartada |
|---|---|---|
| **Centroide L2 por documento** (`compute_document_centroid`) | Un documento tiene múltiples fragmentos (`document_chunks`). Promediar sus embeddings y normalizar el resultado a longitud unitaria (L2) produce un vector representativo estable por documento y reduce el cálculo de similitud de miles de fragmentos a `O(N²)` sobre documentos. | Comparar todos los chunks de todos los documentos entre sí (crecimiento cuadrático sobre fragmentos, lento y ruidoso por coincidencias en encabezados genéricos). |
| **Caché `graph_semantic_edges` con piso `0.45` y tope de `8` vecinos por nodo** | Almacenar en PostgreSQL todas las aristas con similitud `>= 0.45` permite que el usuario mueva el slider de umbral (`0.45`–`0.95`) en la interfaz con consultas SQL instantáneas indexadas por `similarity`, sin recomputar cosenos ni saturar el grafo con una malla densa ilegible. | Calcular similitud coseno en tiempo real en cada petición `GET /api/v1/graph` (bloquea la API al crecer la base de notas) o guardar solo un umbral fijo (impediría ajustar el slider dinámicamente). |
| **Auto-reconstrucción perezosa (lazy rebuild)** | En `GetKnowledgeGraphUseCase`, si el usuario abre el grafo por primera vez cuando ya tiene al menos 2 documentos `indexed` y la tabla `graph_semantic_edges` está vacía, el caso de uso dispara una sola reconstrucción automática. Así las aristas semánticas aparecen de inmediato sin exigir un clic manual previo. | Exigir siempre pulsar "Recalculate Semantic Links" antes de ver cualquier relación semántica (mala experiencia inicial). |
| **Diferenciación visual estricta: línea sólida vs. línea punteada** | Las relaciones **explícitas** (`[[wikilink]]`, `#tag` compartido, mismo grupo) son hechos declarados por el autor y se dibujan con **línea sólida**; las relaciones **semánticas** son inferencias probabilísticas por similitud vectorial y se dibujan con **línea punteada** (`linkLineDash: [5, 4]`) junto a su porcentaje de similitud. | Dibujar todas las aristas con el mismo trazo (confunde enlaces verificados con sugerencias automáticas del modelo de embeddings). |
| **`react-force-graph-2d` en HTML5 Canvas** | La simulación de fuerzas (`d3-force`) agrupada en Canvas mantiene 60 FPS incluso con cientos o miles de nodos y aristas, permitiendo radios proporcionales al grado (`connection_count`), etiquetas adaptativas al zoom y resaltado del vecindario al pasar el cursor. | Librerías basadas en nodos DOM o SVG puros (degradación rápida de rendimiento y reflows pesados a partir de pocos cientos de elementos). |
| **Resolución de `[[wikilinks]]` tolerante a acentos, mayúsculas, slugs y alias** | `build_explicit_edges` reutiliza `extract_wikilinks` (que ignora bloques de código cercados y separa `[[Destino\|Alias]]`) y normaliza títulos mediante descomposición Unicode NFKD + `slugify_title`, evitando enlaces rotos por tildes o mayúsculas. | Comparación exacta de cadenas `title == target` (frágil ante tildes en español o cambios menores de capitalización). |

---

## 3. Cómo crearlo y verificarlo paso a paso desde cero

### Paso 1 — Instalar la librería de visualización en el frontend

Desde el directorio `frontend/`, instalar `react-force-graph-2d`:

```powershell
cd frontend
npm install react-force-graph-2d
```

> **Propósito de la dependencia:** `react-force-graph-2d` envuelve `force-graph` (`d3-force` + renderizado HTML5 Canvas 2D) con declaraciones TypeScript genéricas compatibles con React 18 y `strict: true`.

### Paso 2 — Verificar la cadena de migraciones Alembic (`0005`)

La migración `backend/alembic/versions/0005_create_graph_semantic_edges.py` parte de `0004_create_learning_tables` y crea la tabla `graph_semantic_edges` con claves foráneas `ON DELETE CASCADE` hacia `documents.id`, restricción única sobre `(source_document_id, target_document_id)` e índices en `similarity`, `source_document_id` y `target_document_id`.

Verifica la linealidad del historial sin necesidad de levantar PostgreSQL:

```powershell
cd ..\backend
uv run python -m alembic history
```

Salida esperada en la primera línea:

```text
0004_create_learning_tables -> 0005_create_graph_semantic_edges (head), Create graph_semantic_edges table for cached document-level semantic similarity.
```

### Paso 3 — Ejecutar pruebas unitarias, límites arquitectónicos y linter (sin Docker ni LM Studio)

```powershell
cd backend
uv run python -m pytest -v
uv run ruff check .
```

Cobertura verificada de la Fase 3:
- `tests/unit/test_graph_builder.py`: normalización L2 de centroides, casos borde de similitud coseno, resolución de `[[wikilinks]]` por título/acento/slug/alias, enlaces por etiquetas compartidas y grupo opcional, tope de vecinos semánticos, poda de aristas colgantes y cálculo de `connection_count`.
- `tests/unit/test_graph_use_cases.py`: `RebuildSemanticGraphCacheUseCase`, auto-reconstrucción perezosa en `GetKnowledgeGraphUseCase`, parseo seguro de vectores `pgvector` y registro de rutas OpenAPI (`/api/v1/graph` y `/api/v1/graph/rebuild`).
- `tests/unit/test_architecture_boundaries.py`: confirma cero importaciones de infraestructura o frameworks dentro de `domain/`.

### Paso 4 — Validar tipos estrictos y compilación del frontend

```powershell
cd ..\frontend
npx tsc --noEmit
npm run build
```

Ambas verificaciones deben terminar con código de salida `0` y generar el bundle de producción en `frontend/dist/`.

### Paso 5 — Aplicar la migración y probar los endpoints con Docker Compose

Con Docker Desktop en ejecución desde la raíz del repositorio:

```powershell
# 1. Levantar servicios actualizados
docker compose up --build -d

# 2. Aplicar la migración 0005 en PostgreSQL
docker compose exec backend uv run --no-dev python -m alembic upgrade head

# 3. Forzar el recálculo de la caché de enlaces semánticos
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/graph/rebuild" | ConvertTo-Json

# 4. Consultar el grafo híbrido con un umbral semántico personalizado
Invoke-RestMethod -Method Get -Uri "http://localhost:8000/api/v1/graph?semantic_threshold=0.60&include_explicit=true&include_semantic=true" | ConvertTo-Json -Depth 4
```

### Paso 6 — Verificación visual e integración con Modo Aprendizaje

1. Abre `http://localhost:5173` y selecciona **Knowledge Graph** en la barra lateral.
2. Verifica que las notas aparezcan agrupadas por color de categoría (`group_name`), conectadas por **líneas sólidas** (enlaces `[[wikilink]]` y etiquetas compartidas) y **líneas punteadas** (similitud semántica entre notas indexadas).
3. Desliza **Semantic Similarity Threshold** entre `0.45` y `0.95` para observar cómo aparecen o se filtran las conexiones punteadas en tiempo real.
4. Haz clic en cualquier nodo para abrir el **Node Inspector**, navega entre sus conexiones explícitas y semánticas, y prueba las tres acciones:
   - **Open Note:** abre directamente el editor Markdown en esa nota.
   - **Study This Note:** cambia a **Learning Mode** con esa nota preseleccionada en alcance de documentos.
   - **Study This Cluster:** cambia a **Learning Mode** precargando el nodo y todos sus vecinos visibles para generar un cuestionario o mazo de tarjetas del clúster completo.

---

## Actualización: umbral semántico para `bge-m3`

El umbral predeterminado pasó de `0.72` a `0.60`, porque cada modelo de embeddings usa su propia escala de similitud. Se comparó con 12 notas de ejemplo de 6 temas (6 pares relacionados y 60 no relacionados):

| Modelo y umbral | Pares relacionados visibles | Pares no relacionados visibles |
|---|---|---|
| `nomic-embed-text-v1.5` con `0.72` | 4 de 6 | 6 de 60 |
| `bge-m3` con `0.72` | 1 de 6 | 0 de 60 |
| `bge-m3` con `0.60` | 5 de 6 | 2 de 60 |

Si cambias de modelo, ajusta el control **Semantic Similarity Threshold** y revisa estos valores.
