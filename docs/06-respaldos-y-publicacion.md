# 06 — Importación `.docx`, Respaldos `.zip`, Configuración de IA en UI y Publicación Open Source

Esta guía documenta la **Fase 4** del proyecto: la extensión del pipeline de ingesta para documentos Word (`.docx`) aplicando el Principio Abierto/Cerrado (OCP), el sistema de exportación e importación manual de respaldos portables en `.zip` con reindexación automática, el panel interactivo de configuración de proveedores de IA (**LM Studio**, **OpenAI** y **NVIDIA NIM**) en tiempo de ejecución y el checklist de seguridad previo a publicar el repositorio.

Para revisar el alcance global y la hoja de ruta completa, consulta [docs/planeacion.md](planeacion.md). Para las fases previas, consulta [docs/01-setup-inicial.md](01-setup-inicial.md), [docs/02-notas-markdown-y-persistencia.md](02-notas-markdown-y-persistencia.md), [docs/03-pipeline-rag-y-chat.md](03-pipeline-rag-y-chat.md), [docs/04-modo-aprendizaje-y-sm2.md](04-modo-aprendizaje-y-sm2.md) y [docs/05-grafo-hibrido-red-neuronal.md](05-grafo-hibrido-red-neuronal.md).

---

## 1. Qué se construyó

Se completaron tres bloques funcionales de extremo a extremo respetando la **Arquitectura Hexagonal** y la separación estricta entre componentes presentacionales y capa de servicios en React:

| Bloque | Capa / Archivos | Qué resuelve |
|---|---|---|
| **Parser `.docx` (OCP)** | `backend/src/rag_brain/infrastructure/parsers/document_parsers.py`, `frontend/src/notes/components/NoteListSidebar.tsx`, `backend/tests/unit/test_document_parsers.py` | Agrega `DocxParser` usando `python-docx` para extraer párrafos no vacíos y filas de tablas desde bytes en memoria, registrado en `DocumentParserRegistry` **sin modificar** `ImportDocumentUseCase`. |
| **Respaldos manuales `.zip`** | `domain/entities/backup.py`, `domain/ports/backup_ports.py`, `domain/exceptions.py`, `application/use_cases/backup.py`, `infrastructure/db/postgres_backup_repository.py`, `infrastructure/storage/local_backup_storage.py`, `presentation/schemas/backup.py`, `presentation/routers/backup.py` | Exporta un `.zip` liviano (`GET /api/v1/backup/export`) con `manifest.json`, `database.json` (8 tablas lógicas sin embeddings) y `files/notes/` + `files/imports/`. Permite restaurarlo (`POST /api/v1/backup/import`) en una única transacción con reindexación automática y reconstrucción del grafo semántico. |
| **Configuración dinámica de IA en UI** | `domain/entities/ai_config.py`, `domain/ports/settings_port.py`, `application/use_cases/settings.py`, `infrastructure/config/local_settings_store.py`, `presentation/schemas/settings.py`, `presentation/routers/settings.py`, `presentation/dependencies.py` | Permite configurar proveedores de Chat y Embeddings desde la interfaz web (`/api/v1/settings/ai` y `/api/v1/settings/ai/test`) con presets rápidos, prueba de conexión y detección de modelos sin reiniciar contenedores. Persiste el override en `data/settings.json` (ignorado por Git). |
| **Frontend Settings & Backup** | `shared/api/client.ts` (`downloadBlob`, `deleteJson`), `shared/types/settings.ts`, `shared/types/backup.ts`, `settings/services/*`, `settings/hooks/*`, `settings/components/AIProviderSettingsPanel.tsx`, `settings/components/BackupRestorePanel.tsx`, `settings/SettingsWorkspace.tsx`, `App.tsx`, `styles.css` | Unifica el estado del sistema, la configuración desacoplada de Chat/Embeddings y el módulo de Exportar/Restaurar `.zip` con guardia de confirmación explícita y resumen detallado de restauración. |

---

## 2. Por qué se diseñó así

### Flujo de respaldo y restauración segura

```text
[Exportación: GET /api/v1/backup/export]
PostgreSQL (8 tablas lógicas, sin document_chunks ni graph_semantic_edges)
  + data/notes/* + data/imports/* (sin .gitkeep, sin .env, sin data/settings.json)
        └── ExportBackupUseCase ──▶ second-brain-backup-YYYYMMDD-HHMMSS.zip

[Restauración: POST /api/v1/backup/import]
Archivo .zip subido
  └── ImportBackupUseCase
        ├── 1. Valida integridad ZIP + manifest.json + database.json
        ├── 2. Bloquea Zip Slip y zip bombs (rutas inseguras, entradas y tamaños fuera de límite)
        ├── 3. Guarda tu estado ACTUAL en data/backups/pre-restore-YYYYMMDD-HHMMSS.zip
        │      (conserva los 5 más recientes). Si no puede guardarlo, aborta sin cambiar nada.
        ├── 4. Escribe los archivos nuevos en data/.restore-staging/ (lo visible no cambia)
        ├── 5. Restaura 8 tablas en una sola transacción (documents.indexing_status = "pending")
        │      └── Si falla: rollback de la base y se descarta el staging
        ├── 6. Intercambia carpetas con renombres: notes/ → .restore-previous/, staging → notes/
        │      └── Si falla: deshace los renombres, vuelve a cargar la base anterior y responde
        │          HTTP 500 indicando la ruta del respaldo de seguridad. Si ni siquiera puede
        │          deshacer los renombres, NO borra data/.restore-previous/ y el mensaje pide
        │          recuperar los archivos a mano desde ahí o desde el respaldo de seguridad.
        └── 7. Si reindex=true: reindexa vectores y reconstruye caché semántica
               └── Si LM Studio/IA está offline: conserva todos los datos restaurados y devuelve `reindex_warning`
```

### Decisiones técnicas y alternativas descartadas

| Decisión | Principio / Motivo | Alternativa descartada |
|---|---|---|
| **Exportación lógica en JSON sin embeddings (`includes_embeddings: false`)** | Los vectores (`document_chunks`) y la caché semántica (`graph_semantic_edges`) ocupan decenas de megabytes y dependen del modelo de embeddings activo. Excluirlos genera respaldos livianos, legibles y portables entre máquinas o proveedores, regenerando los vectores al restaurar. | Usar `pg_dump` binario completo (acoplado a la versión exacta de PostgreSQL/`pgvector`, archivos pesados e imposibles de restaurar con otro modelo de embeddings). |
| **Protección estricta contra *Zip Slip* en dos capas** | Tanto `ImportBackupUseCase` (al inspeccionar miembros del `.zip`) como `LocalBackupFileStorage` (al resolver rutas con `Path.is_relative_to`) rechazan `..`, rutas absolutas, barras invertidas, letras de unidad Windows (`C:`) y cualquier archivo fuera de `files/notes/` o `files/imports/`, devolviendo HTTP `400`. | Extraer el archivo con `ZipFile.extractall()` directamente sobre `data/` (vulnerabilidad clásica de sobrescritura de archivos fuera del directorio destino). |
| **Restauración atómica con respaldo de seguridad previo** | Restaurar borra todo lo actual. Antes, la base se confirmaba primero y los archivos se escribían después: si fallaba el disco a mitad de camino, quedaban notas en la base sin su archivo y no había forma de volver atrás. Ahora el caso de uso sigue un orden que siempre deja un estado coherente: respaldo previo (`SafetyBackupStoragePort`) → archivos en *staging* (`stage_user_files`) → transacción de la base → intercambio de carpetas por renombre (`commit_staged_files`, casi instantáneo dentro del mismo disco). Si el intercambio falla, se aplica una **compensación**: se vuelve a cargar el snapshot anterior en la base y se lanza `BackupRestoreFailedError` (HTTP `500`) con la ruta del respaldo. `data/backups/` está dentro de `data/*`, así que Git la ignora y tampoco se incluye en nuevos respaldos. Si un restore anterior quedó interrumpido y dejó archivos en `data/.restore-previous/`, el siguiente restore se niega a continuar en lugar de borrarlos (podrían ser la única copia). Limitación conocida: no hay bloqueo entre restores simultáneos; para una app personal de un solo usuario no se justifica. | Escribir archivos directamente sobre `data/notes/` después del commit (estado mixto ante cualquier error) o una transacción distribuida (2PC) entre PostgreSQL y el sistema de archivos (complejidad desproporcionada para una app personal). |
| **Tolerancia ante IA offline durante la restauración** | Si el usuario restaura un respaldo en una máquina nueva antes de iniciar LM Studio, la base relacional y los archivos locales se restauran por completo y el fallo de conexión se captura en `reindex_warning` para reindexar después desde la UI. | Abortar o revertir la restauración completa si el proveedor de embeddings no responde (mala experiencia en escenarios local-first). |
| **Enmascaramiento de API keys y aislamiento en `data/settings.json`** | `mask_api_key()` impide que las claves completas regresen en respuestas `GET`/`PUT`. Cuando el formulario deja el campo de API key en blanco, `UpdateAISettingsUseCase` (y la prueba de conexión) reutiliza la clave almacenada **solo si la `base_url` no cambió** (`resolve_api_key()`); si apunta a otro host, se usa una clave vacía y hay que escribirla de nuevo. Así nadie puede redirigir la URL a un servidor propio para recibir tu clave en el header `Authorization`. El archivo `data/settings.json` queda excluido por `data/*` en `.gitignore` y nunca se empaqueta en respaldos `.zip`. | Guardar API keys en PostgreSQL (se filtrarían en respaldos lógicos) o exigir editar `.env` y reiniciar Docker cada vez que se prueba un modelo distinto. |
| **Límites de tamaño y protección contra *zip bombs* (HTTP `413`)** | Sin límites, un archivo de pocos KB que se descomprime a varios GB (*zip bomb*) o un upload gigante agotan la memoria y tumban el backend. Hay tres capas: (1) `read_upload_limited()` (`presentation/uploads.py`) lee el upload en bloques de 1 MB y corta apenas supera `MAX_DOCUMENT_UPLOAD_MB` (50) o `MAX_BACKUP_UPLOAD_MB` (500); (2) `ImportBackupUseCase` revisa con `ArchiveLimits` la cantidad de entradas (`MAX_BACKUP_ENTRIES`, 20000) y el tamaño descomprimido declarado de cada entrada y del total (`MAX_BACKUP_UNCOMPRESSED_MB`, 1024) **antes** de descomprimir y antes de tocar la base; `zipfile` nunca lee más allá del `file_size` declarado, así que la cabecera no se puede usar para engañar el chequeo; (3) `DocxParser` aplica lo mismo al `.docx` (que también es un ZIP) con un tope de 200 MB descomprimidos. Todas lanzan `PayloadTooLargeError`, que `main.py` traduce a `413`. | Confiar en `await file.read()` sin tope y en `archive.read()` sin mirar tamaños (cualquier upload o backup malicioso deja al proceso sin memoria). |
| **Parser `.docx` bajo Principio Abierto/Cerrado (OCP)** | `DocxParser` implementa la misma firma del registro (`DocumentParserRegistry`) y se registra para `.docx` sin tocar `ImportDocumentUseCase` ni el router de ingesta. | Añadir condicionales `if ext == ".docx":` dentro del caso de uso de importación (viola OCP y acopla aplicación con infraestructura). |

---

## 3. Guía paso a paso para configurar los 3 proveedores de IA

Puedes configurar el proveedor desde `.env` (valores por defecto) o directamente en la interfaz web en **Settings & Status → AI Provider Configuration** (los cambios se aplican de inmediato sin reiniciar contenedores).

### Opción A — LM Studio (100 % local y privado)

1. Abre **LM Studio** en tu equipo host y descarga:
   - Un modelo de **chat** (por ejemplo, `qwen2.5-7b-instruct` o `llama-3.1-8b-instruct`).
   - Un modelo de **embeddings** (por ejemplo, `text-embedding-bge-m3`, dimensión `1024`).
2. En la pestaña **Developer / Local Server** de LM Studio, carga ambos modelos e inicia el servidor HTTP en el puerto `1234`.
3. Si el backend corre dentro de **Docker Compose**, activa la opción **Serve on Local Network** en LM Studio para aceptar peticiones desde `host.docker.internal`.
4. En **Settings & Status → AI Provider Configuration**:
   - Pulsa el preset **LM Studio (Docker)** (`http://host.docker.internal:1234/v1`) si usas Docker Compose, o **LM Studio (Local)** (`http://localhost:1234/v1`) si ejecutas FastAPI de forma nativa.
   - Pulsa **Test Connection**, haz clic en el modelo detectado para rellenar **Chat Model ID** y pulsa **Save Configuration**.

### Opción B — OpenAI API

1. Obtén tu clave de API en el panel de OpenAI (`sk-...`).
2. En **Settings & Status → AI Provider Configuration**, pulsa el preset **OpenAI**:
   - **Base URL:** `https://api.openai.com/v1`
   - **Chat Model:** `gpt-4o-mini` (u otro modelo compatible)
   - **Embedding Model:** `text-embedding-3-small` (**Dimensions:** `1536`)
3. Ingresa tu API key en **Chat API Key** y **Embedding API Key** (o conserva embeddings locales en LM Studio para reducir costos, ya que ambos modelos están desacoplados).
4. Pulsa **Test Connection** para validar la clave y listar modelos disponibles, luego **Save Configuration**.
5. Si cambiaste el modelo o dimensión de embeddings, ve a **Notes** y pulsa **Reindex All**.

### Opción C — NVIDIA NIM

1. Genera una clave `nvapi-...` en [build.nvidia.com](https://build.nvidia.com/).
2. En **Settings & Status → AI Provider Configuration**, pulsa el preset **NVIDIA NIM**:
   - **Base URL:** `https://integrate.api.nvidia.com/v1`
   - **Chat Model:** `meta/llama-3.1-8b-instruct` (u otro modelo NIM disponible)
   - **Embedding Model:** `nvidia/nv-embedqa-e5-v5` (**Dimensions:** `1024`)
3. Pega tu clave `nvapi-...`, pulsa **Test Connection** y guarda con **Save Configuration**.
4. Si cambiaste el modelo o dimensión de embeddings, ejecuta **Reindex All** en **Notes**.

> **Nota sobre desacoplamiento:** Puedes combinar proveedores (por ejemplo, **Chat** en OpenAI o NVIDIA NIM y **Embeddings** locales en LM Studio) sin invalidar tu índice vectorial.

---

## 4. Cómo verificarlo paso a paso desde cero

### Paso 1 — Verificar que `python-docx` está disponible en el entorno backend

La dependencia `python-docx>=1.1.2` ya se encuentra declarada en `backend/pyproject.toml` (sin instalar LangChain ni LlamaIndex). Para sincronizarla desde cero:

```powershell
cd backend
uv sync
```

### Paso 2 — Ejecutar pruebas unitarias, linter y cadena de migraciones

Todas las pruebas del núcleo (incluyendo `.docx` en memoria, exportación/restauración `.zip`, protección contra *Zip Slip*, enmascaramiento de claves y fronteras AST de Arquitectura Hexagonal) corren sin necesidad de levantar PostgreSQL ni LM Studio:

```powershell
cd backend
uv run python -m pytest -v
uv run ruff check .
uv run python -m alembic history
```

Los límites de tamaño se verifican en `tests/unit/test_upload_limits.py`: generan en memoria un *zip bomb* (1 MB de ceros comprimido a ~1 KB), un backup con demasiadas entradas y un `.docx` sobredimensionado, y comprueban que se rechazan con `PayloadTooLargeError` **sin** llegar a restaurar la base ni a escribir archivos.

La restauración atómica se verifica en `tests/unit/test_atomic_restore.py`: simula fallos en cada etapa (respaldo previo, staging, base de datos e intercambio de carpetas) y comprueba que siempre queda un estado coherente, incluido el *rollback* real de renombres sobre disco.

### Paso 3 — Verificar tipos estrictos y compilación de producción en frontend

```powershell
cd ..\frontend
npx tsc --noEmit
npm run build
```

### Paso 4 — Probar el flujo completo en Docker Compose

```powershell
# Desde la raíz del repositorio
docker compose up --build -d
docker compose exec backend uv run --no-dev python -m alembic upgrade head
```

1. Abre `http://localhost:5173`.
2. En **Notes**, importa un archivo `.docx` con párrafos y tablas y comprueba que se indexa y aparece en el chat RAG.
3. En **Settings & Status**:
   - Prueba la conexión de tu proveedor IA en **AI Provider Configuration** y guarda un ajuste.
   - Pulsa **Export Backup (.zip)** y verifica que el archivo descargado contiene `manifest.json`, `database.json` y `files/`, sin `.env` ni `settings.json`.
   - Sube el `.zip` en **Restore from Backup**, marca la confirmación explícita y verifica el resumen de restauración y reindexación.

---

## 5. Checklist de seguridad antes de publicar el repositorio en GitHub

Ejecuta estos comandos desde la raíz del proyecto antes de hacer `git push` a un repositorio público:

```powershell
# 1. Confirmar que secretos y datos personales están ignorados por Git
git check-ignore -v .env data/settings.json data/notes/ejemplo.md data/imports/ejemplo.docx

# 2. Revisar todos los archivos rastreados y pendientes de commit
git status

# 3. Buscar claves en todo el historial, no solo en los archivos actuales
docker run --rm -v "${PWD}:/repo:ro" ghcr.io/gitleaks/gitleaks:latest git /repo --redact
```

Checklist final:

- [ ] `.env` y `data/settings.json` aparecen como ignorados en `git check-ignore` y no figuran en `git status`.
- [ ] `data/notes/` y `data/imports/` solo contienen `.gitkeep` en el historial de Git.
- [ ] `.env.example` contiene únicamente valores de ejemplo (`change_me_local`, `lm-studio`) y ninguna credencial real.
- [ ] `uv run python -m pytest -v` (incluyendo `test_architecture_boundaries.py`), `uv run ruff check .`, `npx tsc --noEmit` y `npm run build` pasan con código de salida `0`.
- [ ] No se instalaron ni importaron frameworks RAG prohibidos (`langchain`, `llama_index`).
- [ ] Ningún commit expone un correo, una captura o un nombre que no quieras hacer público.

### Protecciones incluidas en el repositorio

| Archivo | Qué hace | Por qué |
|---|---|---|
| `.github/workflows/ci.yml` | Ejecuta pruebas, linter, compilación y Gitleaks en cada pull request. | Ningún cambio llega a `main` sin comprobarse. |
| `.gitleaks.toml` | Permite solo cuatro claves inventadas, y solo en el archivo de pruebas que las usa. | Excluir la carpeta de pruebas completa ocultaría una clave real. |
| `.github/dependabot.yml` | Propone actualizaciones una vez al mes, agrupadas. | Mantiene las dependencias al día sin decenas de pull requests. |
| `SECURITY.md` y `CONTRIBUTING.md` | Explican cómo reportar una vulnerabilidad en privado y cómo contribuir. | Evitan que un fallo se publique en un issue. |
| `.dockerignore` | Deja fuera de las imágenes `.env` y los archivos locales. | El `COPY . .` del frontend los incluiría. |

Las acciones de GitHub se fijan por su commit completo, no por etiqueta: una etiqueta se puede mover a código distinto. El workflow solo tiene permiso de lectura.

### Ajustes de GitHub

Con el plan gratuito, estas opciones solo están disponibles cuando el repositorio es público. Se activan en **Settings** justo después de publicarlo:

1. **Rules → Rulesets:** en `main`, exigir pull request y los checks `Backend`, `Frontend` y `Secret scan`; bloquear el borrado y el force push.
2. **Advanced Security:** activar *Secret scanning*, *Push protection*, *Dependabot alerts* y *Private vulnerability reporting*.
3. **Actions → General:** exigir aprobación para ejecutar workflows de colaboradores externos.
