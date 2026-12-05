# 04 — Modo Aprendizaje Activo: Cuestionarios, Flashcards Editables y Repaso Espaciado SM-2

Esta guía documenta la **Fase 2** del proyecto: el módulo de aprendizaje activo que permite practicar cuestionarios sin distracciones con retroalimentación y citas a las notas fuente, revisar y editar borradores de tarjetas de estudio antes de guardarlas en mazos, y reforzar errores automáticamente con el algoritmo determinista **SM-2** estilo Anki.

Para consultar la hoja de ruta completa, revisa [docs/planeacion.md](planeacion.md). Para las iteraciones anteriores, consulta [docs/01-setup-inicial.md](01-setup-inicial.md), [docs/02-notas-markdown-y-persistencia.md](02-notas-markdown-y-persistencia.md) y [docs/03-pipeline-rag-y-chat.md](03-pipeline-rag-y-chat.md).

---

## 1. Qué se construyó

Se incorporó un flujo completo de estudio activo de extremo a extremo manteniendo la **Arquitectura Hexagonal** (dominio 100 % puro en Python) y **sin frameworks RAG** externos.

| Capa | Archivos creados / actualizados | Responsabilidad |
|---|---|---|
| **Backend — Dominio** (`domain/`) | `entities/learning.py`, `services/sm2.py`, `services/learning_prompts.py`, `ports/learning_ports.py`, `exceptions.py` | Entidades inmutables (`StudyDeck`, `Flashcard`, `FlashcardDraft`, `ReviewLog`, `DeckStats`, `QuizQuestion`, `QuizSession`, `QuizAttemptResult`), algoritmo determinista **SM-2**, cálculo de dominio del mazo, extractor robusto de bloques JSON, evaluación determinista de respuestas y puertos segregados (`typing.Protocol`). |
| **Backend — Aplicación** (`application/`) | `use_cases/learning.py` | Casos de uso SRP: generación y evaluación de cuestionarios, generación de borradores no persistidos, CRUD de mazos y tarjetas, cola de repaso priorizada por errores (`GetDueFlashcardsUseCase`) y registro de repasos SM-2 (`ReviewFlashcardUseCase`). |
| **Backend — Infraestructura** (`infrastructure/`) | `ai/structured_learning_adapter.py`, `db/postgres_learning_repository.py`, `db/models.py`, migración `alembic/versions/0004_create_learning_tables.py` | Adaptador estructurado con validación **Pydantic v2** y bucle de reparación JSON (hasta 2 reintentos), repositorios PostgreSQL y 5 tablas nuevas (`study_decks`, `flashcards`, `flashcard_review_logs`, `quiz_sessions`, `quiz_attempts`). |
| **Backend — Presentación** (`presentation/`) | `schemas/learning.py`, `routers/learning.py`, `dependencies.py`, `main.py` | 14 endpoints REST bajo `/api/v1/learning/*`, inyección de dependencias y traducción de excepciones de dominio (`404`, `422`, `502`). |
| **Backend — Pruebas** (`tests/unit/`) | `test_sm2.py`, `test_learning_prompts_and_eval.py`, `test_structured_learning_adapter.py`, `test_learning_use_cases.py` | Pruebas unitarias deterministas ejecutables sin PostgreSQL ni LM Studio, incluyendo verificación de límites arquitectónicos (`test_architecture_boundaries.py`). |
| **Frontend — Learning** (`frontend/src/`) | `shared/types/learning.ts`, `learning/services/learningService.ts`, `learning/hooks/useLearning.ts`, `learning/LearningWorkspace.tsx`, `learning/components/*` (`StudyScopeSelector`, `QuizPracticeView`, `FlashcardDraftReviewer`, `DeckListPanel`, `AnkiReviewSession`) | Selector de alcance (todas las notas, grupo o documentos), cuestionarios sin distracciones con botón 1-clic "Save as Flashcard", editor de borradores antes de crear/ampliar un mazo, panel de mazos con métricas de dominio y sesión de repaso estilo Anki. |

---

## 2. Por qué se diseñó así

### Flujo de datos del modo aprendizaje

```text
[1. Cuestionarios sin distracciones]
Alcance (Todo / Grupo / Notas)
  └── GenerateQuizUseCase ──▶ StructuredLearningGeneratorAdapter
        ├── ChatModelPort (LM Studio / OpenAI / NVIDIA NIM)
        ├── extract_json_block() + validación Pydantic v2 (hasta 2 reintentos de reparación)
        └── QuizRepositoryPort ──▶ tabla quiz_sessions (JSONB)
              └── SubmitQuizAnswerUseCase ──▶ evaluate_quiz_answer() ──▶ quiz_attempts
                    └── Retroalimentación + cita + 1 clic "Save as Flashcard"

[2. Borradores editables y Mazos SM-2]
Alcance ──▶ GenerateFlashcardDraftsUseCase ──▶ FlashcardDraft[] (NO persistidos aún)
  └── Usuario edita, aprueba o descarta en FlashcardDraftReviewer
        └── CreateDeckUseCase / AddFlashcardsToDeckUseCase ──▶ study_decks + flashcards

[3. Repaso Espaciado Anki (SM-2)]
GetDueFlashcardsUseCase ──▶ Cola ordenada: lapses DESC, next_review_at ASC, ease_factor ASC
  └── Frente ──▶ Revelar Reverso + Cita ──▶ Calificación (Again / Hard / Good / Easy)
        └── ReviewFlashcardUseCase ──▶ calculate_next_sm2_review()
              ├── Actualiza flashcards (repetitions, interval_days, ease_factor, lapses, next_review_at)
              └── Inserta auditoría inmutable en flashcard_review_logs
```

### Reglas del algoritmo SM-2 implementado

El núcleo de programación de repasos vive en `backend/src/rag_brain/domain/services/sm2.py` como función pura determinista (`calculate_next_sm2_review`). Parte de `ease_factor = 2.5` y garantiza un piso mínimo `MIN_EASE_FACTOR = 1.3` para evitar que una tarjeta difícil quede bloqueada indefinidamente en intervalos de un día.

| Calificación | `repetitions` | `interval_days` | `ease_factor` | `lapses` | `next_review_at` |
|---|---|---|---|---|---|
| **`again`** | `0` (reinicia) | `0` | `max(1.3, ef - 0.20)` | `lapses + 1` | `now` (inmediato) |
| **`hard`** | `reps + 1` | `1` si `reps == 0`; si no `max(1, round(interval * 1.2))` | `max(1.3, ef - 0.14)` | sin cambio | `now + interval_days` |
| **`good`** | `reps + 1` | `1` (`reps == 0`) → `6` (`reps == 1`) → `max(1, round(interval * ef))` | `max(1.3, ef)` | sin cambio | `now + interval_days` |
| **`easy`** | `reps + 1` | `4` (`reps == 0`) → `8` (`reps == 1`) → `max(1, round(interval * ef * 1.3))` | `ef + 0.10` | sin cambio | `now + interval_days` |

Además, `compute_deck_stats()` calcula en tiempo real:
- **`due_cards`**: tarjetas con `next_review_at <= now`.
- **`mastered_cards`**: tarjetas con `repetitions >= 2` e `interval_days >= 6`.
- **`struggling_cards`**: tarjetas con `lapses > 0` o `ease_factor < 2.0`.
- **`mastery_percent`**: porcentaje redondeado de `mastered_cards / total_cards`.

La cola de repaso (`GET /api/v1/learning/decks/{deck_id}/due`) ordena siempre por `lapses DESC, next_review_at ASC, ease_factor ASC` para reforzar primero los conceptos fallados.

### Decisiones técnicas y alternativas descartadas

| Decisión | Principio / Motivo | Alternativa descartada |
|---|---|---|
| **Validación Pydantic v2 + bucle de reparación JSON (máx. 2 reintentos)** | Los modelos locales pequeños en LM Studio suelen envolver JSON en bloques Markdown (```` ```json ````), añadir texto adicional o incumplir restricciones (por ejemplo, preguntas de opción múltiple con una sola opción). `extract_json_block()` limpia el envoltorio y, ante error de parseo o esquema, `build_json_repair_messages()` envía el error exacto al modelo para corregirlo. Si agota reintentos, falla de forma explícita con `StructuredGenerationError` (HTTP `502`). | Instalar LangChain/LlamaIndex o aceptar JSON sin validar (provoca fallos silenciosos o errores de renderizado en la UI). |
| **Separar generación de borradores del guardado en mazos** | Las flashcards generadas por IA son más útiles cuando el estudiante revisa, reformula o descarta tarjetas ruidosas antes de incorporarlas a su agenda SM-2. Por eso `/flashcards/generate-drafts` no escribe en base de datos y deja el control al usuario antes de invocar `POST /decks` o `POST /decks/{id}/flashcards`. | Persistir directamente tarjetas sin revisión humana (contamina los mazos con tarjetas redundantes o imprecisas). |
| **Evaluación determinista en dominio (`evaluate_quiz_answer`)** | Evita una llamada extra al LLM por cada respuesta del estudiante, ofrece latencia instantánea y permite pruebas unitarias reproducibles. Soporta tolerancia a acentos/mayúsculas, prefijos de opción (`A)`, `1.`), verdadero/falso bilingüe (`True/False` y `Verdadero/Falso`) y coincidencia de palabras clave normalizadas para respuesta corta. | Invocar al LLM para calificar cada clic en opción múltiple o verdadero/falso (lento y no determinista). |
| **Algoritmo SM-2 puro en `domain/services/sm2.py`** | Cumple SRP y aislamiento de dominio: recibe fecha `now` explícita como parámetro, sin llamadas a `datetime.now()` ocultas ni SQLAlchemy, lo que permite probar secuencias completas de meses en milisegundos. | Mezclar cálculos de fecha dentro del repositorio SQLAlchemy o del router HTTP. |

---

## 3. Cómo crearlo y verificarlo paso a paso desde cero

### Paso 1 — Verificar la cadena de migraciones Alembic (`0004`)

La migración `backend/alembic/versions/0004_create_learning_tables.py` parte de `0003_create_chunks_and_chat_tables` y crea las tablas `study_decks`, `flashcards`, `flashcard_review_logs`, `quiz_sessions` y `quiz_attempts` con claves foráneas (`ON DELETE CASCADE` para hijos y `ON DELETE SET NULL` hacia `documents.id`) e índices (`ix_flashcards_deck_id`, `ix_flashcards_next_review_at`, `ix_quiz_attempts_session_id`).

Comprueba la linealidad sin necesidad de levantar PostgreSQL:

```powershell
cd backend
uv run python -m alembic history
```

Salida esperada en la primera línea:

```text
0003_create_chunks_and_chat_tables -> 0004_create_learning_tables (head), Create Active Learning tables (decks, flashcards, review logs, quizzes, attempts).
```

### Paso 2 — Ejecutar pruebas unitarias deterministas y verificación estática (sin Docker ni LM Studio)

No se requiere ninguna dependencia nueva en `pyproject.toml` ni en `package.json`: todo se apoya en Python estándar, Pydantic v2, SQLAlchemy 2.0, FastAPI y React + TypeScript ya instalados.

```powershell
# Backend: pruebas unitarias (SM-2, prompts/evaluación, reintentos JSON, casos de uso y límites hexagonales)
cd backend
uv run python -m pytest -v
uv run ruff check .

# Frontend: tipado estricto TypeScript + compilación de producción Vite
cd ..\frontend
npx tsc --noEmit
npm run build
```

### Paso 3 — Aplicar la migración `0004` en Docker Compose

```powershell
# Desde la raíz del repositorio
docker compose up --build -d

# Aplicar la migración 0004 (head) en PostgreSQL
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

### Paso 4 — Probar el flujo de aprendizaje en la interfaz y la API

1. Abre `http://localhost:5173` y selecciona **Learning Mode** en la barra lateral.
2. En **Study Scope & AI Generator**, elige el alcance (*All Notes*, *By Group* o *Specific Notes*).
3. **Flujo de cuestionario:** selecciona cantidad y tipos de pregunta y haz clic en **Generate Quiz**. Responde pregunta por pregunta, revisa la explicación y el fragmento citado, abre la nota fuente si deseas profundizar o haz clic en **Save as Flashcard** ante un error para guardarlo automáticamente para repaso espaciado.
4. **Flujo de flashcards editables y SM-2:** haz clic en **Generate Flashcard Drafts**, edita o descarta las tarjetas que quieras, elige un título de mazo y guarda las aprobadas. Luego pulsa **Study Due Cards** para iniciar una sesión sin distracciones estilo Anki (*Reveal Answer* → *Again / Hard / Good / Easy*).

Endpoints disponibles en `http://localhost:8000/docs` bajo el tag `learning`:

| Método y ruta | Propósito |
|---|---|
| `POST /api/v1/learning/quizzes/generate` | Genera y persiste un cuestionario validado desde el alcance elegido. |
| `GET /api/v1/learning/quizzes` | Lista sesiones de cuestionarios guardadas. |
| `GET /api/v1/learning/quizzes/{quiz_id}` | Obtiene un cuestionario con sus intentos registrados. |
| `POST /api/v1/learning/quizzes/{quiz_id}/answer` | Evalúa una respuesta y devuelve retroalimentación + cita fuente. |
| `POST /api/v1/learning/flashcards/generate-drafts` | Genera borradores editables de flashcards sin persistirlos. |
| `POST /api/v1/learning/decks` / `GET /api/v1/learning/decks` | Crea mazos (con tarjetas iniciales opcionales) y lista mazos con `DeckStats`. |
| `GET /api/v1/learning/decks/{deck_id}` / `DELETE /api/v1/learning/decks/{deck_id}` | Consulta detalle completo de un mazo o lo elimina en cascada. |
| `POST /api/v1/learning/decks/{deck_id}/flashcards` | Agrega una o más tarjetas a un mazo existente. |
| `PUT /api/v1/learning/flashcards/{flashcard_id}` / `DELETE /api/v1/learning/flashcards/{flashcard_id}` | Edita texto preservando el progreso SM-2 o elimina la tarjeta. |
| `GET /api/v1/learning/decks/{deck_id}/due` | Obtiene la cola de tarjetas pendientes priorizando errores (`lapses DESC`). |
| `POST /api/v1/learning/flashcards/{flashcard_id}/review` | Aplica calificación SM-2 (`again`, `hard`, `good`, `easy`) y registra `ReviewLog`. |

---

## 4. Checklist de verificación

- [ ] `uv run python -m pytest -v` pasa al 100 % incluyendo `test_architecture_boundaries.py`, `test_sm2.py`, `test_learning_prompts_and_eval.py`, `test_structured_learning_adapter.py` y `test_learning_use_cases.py`.
- [ ] `uv run ruff check .` reporta `All checks passed!`.
- [ ] `uv run python -m alembic history` muestra `0004_create_learning_tables (head)`.
- [ ] `npx tsc --noEmit` y `npm run build` completan sin errores.
- [ ] En `Learning Mode` es posible generar cuestionarios, guardar errores como flashcard en 1 clic, editar borradores antes de crear un mazo y calificar tarjetas con *Again / Hard / Good / Easy*.

---

## Siguiente paso

Con la **Fase 2** completada, la siguiente iteración corresponde a la **Fase 3 — Vista Red Neuronal (Grafo Híbrido)**: enlaces explícitos `[[nota]]`, cálculo de similitud semántica entre documentos y visualización interactiva con `react-force-graph-2d` (ver [docs/planeacion.md](planeacion.md)).
