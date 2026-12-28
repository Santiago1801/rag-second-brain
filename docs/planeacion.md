# Planeación del Proyecto: Segundo Cerebro RAG para Aprendizaje

Aplicación web local-first y open-source que combina un **segundo cerebro** (creación de notas Markdown, importación de documentos, chat RAG con citas y grafo de conocimiento híbrido) con un **modo de aprendizaje activo** (cuestionarios interactivos y tarjetas de estudio con repaso espaciado estilo Anki). Pensada inicialmente para uso personal con publicación pública en repositorio, priorizando simplicidad de configuración, privacidad local y respaldo manual sencillo.

---

## 1. Alcance y Límites

### Dentro del alcance
- Creación y edición de notas en formato `.md` con barra de herramientas guiada.
- Importación de documentos externos (`.md`, `.txt`, `.pdf`, `.docx`) para alimentar la base de conocimiento.
- Chat RAG sobre toda la base o filtrado por grupos/documentos, con citas a las fuentes.
- Vista de grafo ("red neuronal") con conexiones híbridas (explícitas y semánticas) y agrupación temática.
- Modo de aprendizaje sobre documentos seleccionados: cuestionarios sin distracciones y tarjetas de estudio (flashcards) con algoritmo de repaso espaciado para reforzar errores.
- Soporte para IA local mediante **LM Studio**, además de **OpenAI** y **NVIDIA NIM**.
- Almacenamiento 100 % local con exportación e importación manual de respaldos en `.zip`.

### Fuera de alcance inicial (v1)
- Multiusuario o permisos por roles. (Sí existe un login opcional de un único usuario: ver [09-autenticacion.md](09-autenticacion.md).)
- Sincronización automática en tiempo real con servicios en la nube.
- Aplicaciones nativas de escritorio o móviles empaquetadas.
- OCR automático para PDFs escaneados sin capa de texto (se contempla como mejora futura).

---

## 2. Arquitectura y Decisiones Técnicas

El backend seguirá principios de **Arquitectura Limpia / Hexagonal** (dominio desacoplado de proveedores de IA, parsers de archivos y base vectorial) para permitir cambiar modelos o motores sin reescribir la lógica de negocio.

| Área | Decisión | Justificación |
|---|---|---|
| **Frontend** | React + TypeScript (Vite) | Tipado estricto y ecosistema maduro para editores Markdown e interfaces interactivas. Interfaz documentada en [08-interfaz-cristal.md](08-interfaz-cristal.md). |
| **Visualización de grafo** | `react-force-graph-2d` (Canvas + `d3-force`) | Comportamiento orgánico estilo red neuronal, alto rendimiento en Canvas con cientos/miles de nodos y diferenciación sencilla entre enlaces explícitos y semánticos. |
| **Backend** | FastAPI (Python) | Excelente soporte para pipelines de IA/NLP, validación estricta con Pydantic y documentación OpenAPI automática. |
| **Orquestación RAG / IA** | Sin framework (SDK oficial `openai` + Pydantic + librerías puntuales) | Se descartan LangChain y LlamaIndex para mantener control total sobre chunking, citas y reintentos JSON con modelos locales, evitar abstracciones innecesarias y mantener el repositorio liviano. |
| **Proveedores de IA** | Adaptador unificado **OpenAI-compatible** | **LM Studio**, **OpenAI** y **NVIDIA NIM** exponen APIs compatibles con OpenAI; un solo adaptador configurable (`base_url`, `api_key`, `model`) cubre los tres. |
| **Embeddings** | Modelo de embeddings desacoplado del modelo de chat | Permite cambiar de modelo conversacional (local o nube) sin invalidar el índice vectorial. Recomendación inicial: modelo local estable en LM Studio o `sentence-transformers`. |
| **Base de datos y vectores** | **PostgreSQL 16 + `pgvector` + `tsvector`** | Un solo motor transaccional de nivel producción para metadatos, historial de chats, mazos, progreso SM-2, aristas del grafo, búsqueda full-text y búsqueda vectorial (índices HNSW), con concurrencia real durante la indexación en segundo plano. |
| **Repaso espaciado** | Algoritmo **SM-2** (evolucionable a FSRS) | Estándar probado estilo Anki, simple de implementar, determinista y fácil de cubrir con pruebas unitarias. |
| **Ejecución y entorno** | **Docker Compose** (`frontend`, `backend`, `postgres/pgvector`) + `.env.example` | Arranque reproducible en un solo comando sin requerir instalación manual de PostgreSQL ni compilación de `pgvector` en el equipo host. |

### Estructura de almacenamiento local (Fuente de verdad)

Los archivos del usuario viven en un único directorio local (`data/`, excluido de Git) montado como volumen, mientras que los datos estructurados y vectores se persisten en PostgreSQL (volumen de Docker):

```text
data/
├── notes/       # Notas creadas en la app en Markdown puro (.md + frontmatter YAML)
└── imports/     # Documentos importados (.pdf, .docx, .txt, .md)
```

> **Estrategia de respaldo manual:** la app ofrecerá un botón de **Exportar respaldo (`.zip`)** que empaqueta `data/notes/`, `data/imports/` y una exportación lógica de PostgreSQL (metadatos, chats, mazos, aristas explícitas y progreso SM-2, excluyendo los embeddings regenerables para mantener el archivo liviano). Al importar un respaldo en otra máquina, el sistema restaura los archivos y tablas y regenera el índice vectorial automáticamente.

---

## 3. Módulos Funcionales

### 3.1 Editor y Gestor de Documentos
- **Editor Markdown guiado:** barra de inserción rápida para encabezados, subtítulos, listas, tablas, bloques de código, citas, bloques destacados y enlaces internos (`[[nombre-nota]]`), con vista previa en vivo.
- **Metadatos por documento:** título, grupo/categoría principal (ej. Programación, Estudio, Documentación), etiquetas y estado de indexación.
- **Importación multiformato:** carga de `.md`, `.txt`, `.pdf` y `.docx` con extracción de texto y detección de cambios mediante hash para evitar reindexaciones innecesarias.

### 3.2 Chat RAG (Segundo Cerebro)
- Consulta general sobre toda la base de conocimiento o acotada a grupos/documentos específicos.
- **Recuperación híbrida:** combinación de búsqueda semántica (`pgvector`) y búsqueda por palabras clave (`tsvector` + índice GIN en PostgreSQL) para no perder precisión en términos técnicos exactos (comandos, funciones, códigos de error).
- **Respuestas con citas verificables:** cada respuesta referencia los documentos y fragmentos utilizados, con acceso directo para abrir la nota fuente.
- Historial de conversaciones guardado localmente.

### 3.3 Vista Red Neuronal (Grafo Híbrido)
- **Renderizado (`react-force-graph-2d`):** grafo interactivo en Canvas con física de fuerzas que agrupa clústeres de forma orgánica; al hacer clic en un nodo se despliega un panel lateral con vista previa y acciones.
- **Nodos:** notas y documentos coloreados por grupo/categoría, con tamaño opcional según cantidad de conexiones.
- **Conexiones híbridas (diferenciadas visualmente):**
  - *Explícitas (línea sólida):* enlaces `[[nota]]`, pertenencia al mismo grupo o etiquetas compartidas.
  - *Semánticas (línea punteada):* enlaces sugeridos/calculados por similitud coseno entre embeddings por encima de un umbral configurable desde la UI.
- **Interacción:** filtros por grupo o etiqueta, búsqueda rápida de nodos, vista previa lateral y acción directa para iniciar una sesión de estudio con un subconjunto o clúster de nodos.

### 3.4 Modo Aprendizaje (Cuestionarios + Estilo Anki)
- **Selección de alcance:** el usuario elige explícitamente qué documentos o grupos desea estudiar.
- **Cuestionarios interactivos (enfoque sin distracciones):**
  - Preguntas de opción múltiple, verdadero/falso y respuesta corta.
  - Retroalimentación inmediata indicando por qué una respuesta es correcta o incorrecta, enlazando el fragmento de la nota fuente.
- **Tarjetas de estudio (Flashcards / Quick Notes):**
  - Generación asistida por IA a partir de los documentos seleccionados, con posibilidad de editar, aprobar o descartar tarjetas antes de guardarlas en un mazo.
- **Repaso espaciado y refuerzo de errores (SM-2):**
  - Calificación por tarjeta/pregunta (*Otra vez / Difícil / Bien / Fácil*).
  - Cola de repaso que prioriza automáticamente los conceptos fallados o con mayor dificultad.
  - Registro básico de dominio por documento y por mazo.

### 3.5 Configuración de Proveedores de IA
- Panel de configuración en la interfaz para gestionar perfiles de proveedor:
  - **LM Studio:** URL local (`http://host.docker.internal:1234/v1` cuando el backend corre en Docker y LM Studio en el host; `http://localhost:1234/v1` en ejecución nativa), con detección automática de modelos cargados.
  - **OpenAI / NVIDIA NIM:** `base_url`, `api_key` (guardada solo localmente, nunca en el repositorio) y modelo activo.
- Botón de **Probar conexión** y selector independiente para el **modelo de chat** y el **modelo de embeddings**.

---

## 4. Pipeline RAG y Generación Estructurada

1. **Ingesta:** detección de formato y extracción de texto limpio mediante librerías puntuales (`.md`/`.txt` nativos, `pymupdf` para `.pdf`, `python-docx` para `.docx`).
2. **Chunking consciente de estructura:** división por encabezados en Markdown y por párrafos con solapamiento en documentos planos/PDF, conservando metadatos (`doc_id`, título, sección, grupo).
3. **Indexación:** generación de embeddings con el modelo configurado y almacenamiento conjunto en PostgreSQL (`pgvector` + columna `tsvector` para búsqueda full-text).
4. **Recuperación:** búsqueda híbrida + filtrado opcional por grupo/documentos seleccionados.
5. **Generación validada:**
   - Para el **chat**, inyección estricta de contexto con instrucciones para citar fuentes y admitir cuando la información no está en las notas.
   - Para **cuestionarios y flashcards**, salida estructurada en JSON validada con Pydantic (con reintento controlado en caso de respuesta mal formada por modelos locales pequeños).

---

## 5. Hoja de Ruta por Fases

### Fase 1 — MVP: Segundo Cerebro + RAG Base
- [x] Estructura del monorepo (`frontend/`, `backend/`, `docker-compose.yml` con PostgreSQL + `pgvector`, `data/` en `.gitignore`, `.env.example`).
- [x] Adaptador OpenAI-compatible funcionando con **LM Studio** (y configurable para OpenAI / NVIDIA NIM).
- [x] Editor Markdown con barra guiada, guardado en `data/notes/*.md` y gestión de grupos/etiquetas.
- [x] Importación inicial de `.md`, `.txt` y `.pdf` + pipeline de chunking e indexación incremental.
- [x] Chat RAG global y filtrado con citas verificables a las notas fuente.

### Fase 2 — Modo Aprendizaje (Cuestionarios + Repaso Espaciado)
- [x] Selector de documentos/grupos para sesiones de estudio.
- [x] Generación estructurada (JSON + validación Pydantic) de cuestionarios y flashcards.
- [x] Interfaz de práctica sin distracciones con retroalimentación inmediata y referencia a la fuente.
- [x] Persistencia de mazos, historial de errores y programación de repasos con algoritmo **SM-2**.

### Fase 3 — Vista Red Neuronal (Grafo Híbrido)
- [x] Parser de enlaces internos `[[nota]]` y gestión de categorías/etiquetas.
- [x] Cálculo y caché de similitud semántica entre documentos con umbral configurable.
- [x] Visualización interactiva del grafo con `react-force-graph-2d`, agrupación visual, filtros y diferenciación entre enlaces explícitos y semánticos.
- [x] Acceso rápido desde el grafo para abrir notas o crear sesiones de estudio a partir de un clúster.

### Fase 4 — Respaldos, Formatos Adicionales y Publicación Open Source
- [x] Soporte de importación para `.docx`.
- [x] Exportación e importación de respaldos manuales en `.zip` con reindexación automática.
- [x] Guía de inicio rápido en `README.md` y documentación/capturas de configuración para Docker Compose, LM Studio, OpenAI y NVIDIA.
- [x] Pruebas automatizadas del núcleo (chunking, algoritmo SM-2, adaptador de IA, exportación/importación).

---

## 6. Riesgos Técnicos y Mitigaciones

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Cambiar el modelo de embeddings con un índice ya creado | Búsquedas erróneas o incompatibilidad de dimensiones | Registrar `embedding_model` y dimensión en PostgreSQL; mostrar alerta y ofrecer reindexación guiada si cambia. |
| Conexión desde backend en Docker hacia LM Studio en el equipo host | Error de `Connection refused` al usar `localhost` dentro del contenedor | Configurar `extra_hosts: ["host.docker.internal:host-gateway"]` en `docker-compose.yml` y usar `http://host.docker.internal:1234/v1` como URL por defecto para Docker. |
| Modelos locales pequeños en LM Studio devuelven JSON inválido | Fallos al generar cuestionarios o tarjetas | Usar salidas estructuradas (`response_format`) cuando estén disponibles, validar con Pydantic y aplicar reintento con prompt de corrección. |
| PDFs escaneados (solo imágenes) | Documento indexado vacío sin que el usuario lo note | Validar cantidad mínima de texto extraído y mostrar advertencia clara al usuario. |
| Fuga accidental de API keys al subir el repo público | Compromiso de credenciales personales | Mantener `.env` y `data/` en `.gitignore`, ofrecer `.env.example` limpio y almacenar credenciales de UI únicamente en configuración local ignorada por Git. |
| Reindexar toda la base ante cada pequeña edición | Lentitud innecesaria en equipos locales | Guardar hash de contenido por documento y reindexar únicamente los archivos modificados. |

---

## 7. Próximo Paso

Con la arquitectura y el stack cerrados, el siguiente paso es preparar el entorno base e iniciar la **Fase 1 (MVP)**:
1. Inicializar el repositorio Git con `.gitignore` estricto (`data/`, `.env`) y `.env.example`.
2. Crear el esqueleto del monorepo (`docker-compose.yml` con `pgvector/pgvector:pg16`, `backend/` con arquitectura hexagonal en FastAPI + Alembic, y `frontend/` con React + TypeScript + Vite).
3. Implementar el primer slice vertical: conexión validada con LM Studio + creación/ingesta de una nota `.md` + primera consulta RAG con cita verificable.
