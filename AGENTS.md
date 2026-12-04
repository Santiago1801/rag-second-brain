# AGENTS.md — Reglas de Desarrollo del Proyecto

Contrato operativo para cualquier agente o desarrollador que programe en este repositorio.
Antes de implementar nuevas funcionalidades, consultar [docs/planeacion.md](docs/planeacion.md) como fuente de verdad del alcance, stack y hoja de ruta.

---

## 1. Arquitectura Hexagonal y Clean Architecture (Regla de Dependencias)

La dirección de dependencias apunta **siempre hacia el dominio**. Ninguna capa interna puede importar de una capa externa.

### Backend (`backend/src/` — FastAPI + Python)
```text
presentation (routers FastAPI, DTOs HTTP, DI)
      │
      ▼
application  (casos de uso / servicios de aplicación)
      │
      ▼
domain       (entidades, value objects, reglas puras, excepciones y puertos)
      ▲
      │ (implementa puertos)
infrastructure (PostgreSQL/pgvector, cliente OpenAI-compatible, parsers, filesystem data/)
```

- **`domain/`**: Python puro + tipado estándar. **Prohibido** importar FastAPI, SQLAlchemy/psycopg, `openai`, `pymupdf`, `python-docx` o leer variables de entorno.
- **`application/`**: Un caso de uso por operación de negocio. Orquesta entidades y puertos; no contiene SQL, llamadas HTTP ni lógica de serialización web.
- **`infrastructure/`**: Implementa los puertos definidos en `domain/`. Encapsula detalles de PostgreSQL (`pgvector`/`tsvector`), LM Studio/OpenAI/NVIDIA, extracción de documentos y almacenamiento en `data/`.
- **`presentation/`**: Solo recibe requests, valida entrada/salida HTTP, invoca casos de uso y traduce excepciones de dominio a códigos HTTP.

### Frontend (`frontend/src/` — React + TypeScript)
- Organizar por módulos funcionales (`notes`, `chat`, `graph`, `learning`, `settings`) y utilidades compartidas (`shared`).
- Separar **componentes presentacionales** (UI pura por props) de **hooks/servicios** (estado, llamadas a la API y transformación de datos).
- Ningún componente UI debe hacer `fetch` directo con URLs hardcodeadas; todo acceso al backend pasa por clientes tipados en la capa de servicios.

---

## 2. Principios SOLID Aplicados al Código

- **SRP (Responsabilidad Única):** Funciones y clases cortas con una única razón de cambio. Separar lógica pura (chunking, cálculo SM-2, extracción de `[[wikilinks]]`, fusión de resultados híbridos) en funciones puras y reutilizables.
- **OCP (Abierto/Cerrado):** Agregar un nuevo formato de documento o proveedor de IA debe hacerse creando un nuevo adaptador que implemente un puerto existente, sin modificar casos de uso.
- **LSP (Sustitución de Liskov):** Todo adaptador (LM Studio, OpenAI, NVIDIA NIM, parsers) debe respetar el mismo contrato y lanzar errores de dominio consistentes.
- **ISP (Segregación de Interfaces):** Mantener puertos pequeños y específicos (`ChatModelPort` separado de `EmbeddingPort`, `DocumentParserPort`, `DocumentRepository`, `VectorSearchPort`). Evitar puertos monolíticos.
- **DIP (Inversión de Dependencias):** Los casos de uso dependen únicamente de interfaces/protocolos (`typing.Protocol` / `ABC`) inyectados desde el contenedor o módulo de composición (`dependencies.py`).

---

## 3. Restricciones Técnicas Innegociables

- **Sin frameworks RAG:** No instalar ni usar LangChain ni LlamaIndex. Usar el SDK oficial `openai` (adaptador OpenAI-compatible para LM Studio, OpenAI y NVIDIA NIM), Pydantic y librerías puntuales (`pymupdf`, `python-docx`).
- **Desacoplamiento Chat vs Embeddings:** Nunca acoplar el modelo de chat al modelo de embeddings. Persistir y validar el modelo/dimensión de embeddings al indexar y consultar.
- **Salidas estructuradas validadas:** Toda generación de cuestionarios y flashcards debe validarse con esquemas Pydantic y contemplar reintento controlado ante JSON mal formado de modelos locales.
- **Persistencia unificada:** Usar PostgreSQL 16 + `pgvector` + `tsvector` gestionado con migraciones (Alembic) y ejecutado vía Docker Compose.
- **Entorno Docker + LM Studio:** Respetar configuración por variables de entorno (`host.docker.internal:1234/v1` en Docker, `localhost:1234/v1` en local).
- **Seguridad (repositorio público):** Nunca escribir ni commitear API keys, archivos `.env` ni contenido de `data/`. Mantener `.env.example` actualizado ante cada nueva variable.

---

## 4. Documentación Educativa Obligatoria (`./docs/`)

Este proyecto tiene un fin educativo explícito: cualquier persona (incluido el autor) debe poder **reconstruir el proyecto completo desde una carpeta vacía**, entendiendo cada comando y cada decisión técnica.

- **Guía reproducible desde cero:** documentar incluso la creación e inicialización de cada parte del proyecto (inicializar Git, crear el proyecto de backend Python/FastAPI y su entorno virtual, generar el proyecto de frontend React/TypeScript con Vite, instalar cada dependencia indicando para qué sirve, configurar Docker Compose, variables de entorno y migraciones de base de datos).
- Al crear un módulo, configurar infraestructura o tomar una decisión arquitectónica, documentar en `./docs/`:
  1. **Qué se construyó** y qué problema resuelve.
  2. **Por qué se diseñó así** (qué patrón/principio se aplicó y qué alternativa se descartó).
  3. **Cómo crearlo y ejecutarlo paso a paso desde cero** (comandos exactos de creación/instalación, estructura de archivos, flujo de datos y cómo verificar que funciona).
- Organizar los documentos en `./docs/` de forma progresiva y numerada por paso o fase (ej. `docs/01-setup-inicial.md`, `docs/02-backend-hexagonal.md`, etc.) manteniendo un índice o referencias cruzadas con `docs/planeacion.md` para evitar duplicación.
- Escribir la documentación en español claro y neutral; usar diagramas simples, bloques de comandos copiables o tablas cuando reduzcan la carga cognitiva.

---

## 5. Calidad, Tipado y Pruebas

- **Tipado estricto:** Type hints obligatorios en todo el código Python y `strict: true` en TypeScript (evitar `any` sin justificación explícita).
- **Pruebas del núcleo primero:** Toda regla de dominio y función pura crítica (chunking, algoritmo SM-2, parser de enlaces `[[nota]]`, validación de cuestionarios) debe tener pruebas unitarias ejecutables sin levantar LM Studio ni PostgreSQL (usando fakes/mocks de los puertos).
- **Cambios enfocados:** Evitar refactors no solicitados fuera del alcance de la tarea actual.
- **Commits:** Usar Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`), en unidades revisables que incluyan código, tests y documentación relacionada.

---

## 6. Checklist Antes de Cerrar Cada Tarea

- [ ] `domain/` no importa librerías de infraestructura ni frameworks.
- [ ] Las funciones y clases cumplen SOLID y tienen puertos pequeños y bien tipados.
- [ ] No se introdujeron frameworks RAG prohibidos ni credenciales/archivos locales en Git.
- [ ] Existen pruebas unitarias para la lógica de negocio agregada o modificada.
- [ ] Se documentó en `./docs/` el **qué**, **por qué** y **cómo recrearlo paso a paso desde cero** (incluyendo comandos de creación, instalación y verificación).
