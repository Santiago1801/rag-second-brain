# 08 — Interfaz "Cristal"

Rediseño visual de todo el frontend: paneles translúcidos sobre un fondo de estrellas, navegación superior en cápsula y pantallas sin distracciones para estudiar. No cambia la API ni elimina funciones: cambia cómo se presentan.

---

## 1. Qué se construyó y qué problema resuelve

La interfaz anterior concentraba todos los estilos en un único `styles.css` y mostraba casi todo al mismo tiempo. Ahora cada pantalla tiene una acción principal clara:

| Pantalla | Qué ofrece |
|---|---|
| **Notes** | Lista de notas, editor Markdown con barra de formato y vista previa al lado (`Edit` / `Split` / `Preview`), y la vista **Connections**, que muestra la nota rodeada de sus notas relacionadas. |
| **RAG Chat** | Conversaciones, respuestas con citas `[1]` seleccionables y panel **Sources** con el pasaje exacto de cada cita. |
| **Graph** | El grafo ocupa toda la ventana; filtros e inspector flotan encima. |
| **Learning** | Tarjetas pendientes del día, mazos y creación desde notas. El repaso, los cuestionarios y los borradores ocultan la navegación. |
| **Settings** | Pestañas: estado del sistema, categorías, proveedor de IA y respaldos. |

Además hay dos accesos nuevos: los `[[wikilinks]]` de la vista previa abren la nota enlazada, y desde **Connections** se puede enviar una pregunta directamente al chat.

---

## 2. Por qué se diseñó así

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| **Tokens CSS (`:root`) y CSS por módulo** | Un color o radio se cambia en un solo lugar y cada módulo conserva sus propios estilos. | Tailwind o una biblioteca de componentes: agrega dependencias sin necesidad para cinco pantallas. |
| **Fuente Inter incluida en el repositorio** | La aplicación es local y debe verse igual sin conexión. | Google Fonts: requiere internet y expone visitas a un tercero. |
| **Estrellas en `<canvas>` y estrella fugaz en CSS** | Las estrellas se dibujan una vez por tamaño de ventana, sin un ciclo de animación continuo. | Animar todo el cielo en cada fotograma: consume CPU mientras se escribe. |
| **`HeaderAction` como portal de React** | Cada módulo define su acción principal sin que `AppShell` conozca a los módulos. | Pasar cada acción por props desde `App.tsx`. |
| **`useFocusMode`** | La pantalla de estudio declara que necesita foco y la cabecera se oculta. | Rutas o layouts separados. |
| **Paneles de Settings siempre montados (`hidden`)** | Cambiar de pestaña no borra un formulario sin guardar. | Montar solo la pestaña activa. |
| **Plugin remark propio para `[1]` y `[[nota]]`** | Trabaja sobre el árbol Markdown, por lo que nunca altera los bloques de código. | Reemplazar texto con expresiones regulares antes de renderizar. |

Accesibilidad: con `prefers-reduced-motion` no aparece la estrella fugaz, el foco de teclado es visible y los estados se indican con texto o icono además del color.

---

## 3. Estructura de archivos

```text
frontend/src/
├── App.tsx                     # Módulo activo y navegación entre módulos
├── assets/fonts/               # Inter (woff2) y su licencia OFL
├── shared/
│   ├── components/             # AppShell, StarField, Banner, Icon, SegmentedControl, AskBar
│   ├── hooks/useMediaQuery.ts
│   └── utils/                  # starfield.ts, remarkInlineTokens.ts
├── notes/                      # + NoteConnectionsView, LinkedNotes, utils/wikilinks, utils/neighborhood
├── chat/                       # + SourcesPanel, utils/citations
├── graph/                      # Filtros e inspector flotantes
├── learning/                   # + ReviewHero, DeckDetailPanel, FocusHeader, SourceExcerpt
├── settings/                   # SettingsWorkspace con pestañas
└── styles/
    ├── index.css               # Orden de importación
    ├── base.css                # Tokens, fondo, cabecera y controles compartidos
    └── markdown.css, notes.css, chat.css, graph.css, learning.css, settings.css
```

### Flujo de una pregunta desde Connections

```text
NoteConnectionsView (AskBar)
      │ onAskNotes(pregunta)
      ▼
App.tsx  → guarda pendingQuestion y activa "chat"
      │
      ▼
ChatWorkspace → envía la pregunta una sola vez → onPendingQuestionConsumed()
```

---

## 4. Cómo recrearlo paso a paso desde cero

Requisito: el frontend de [01-setup-inicial.md](01-setup-inicial.md). No se instala ninguna dependencia nueva.

1. **Fuente.** Copiar los archivos `latin` y `latin-ext` de Inter Variable en `src/assets/fonts/` junto con su licencia, y declararlos con `@font-face` en `styles/base.css`.
2. **Tokens.** Definir en `:root` los colores, radios y espacios (`--page`, `--glass`, `--accent`, `--radius-panel`, `--gap`). Los estilos de los módulos usan estas variables.
3. **Punto de entrada.** Crear `styles/index.css` con un `@import` por archivo, `base.css` primero, e importarlo desde `main.tsx`.
4. **Fondo.** Crear `StarField`, que dibuja las estrellas en un `<canvas>` fijo detrás del contenido, y animar la estrella fugaz con `@keyframes` y una pausa larga.
5. **Estructura.** Crear `AppShell` con la navegación, el espacio para `HeaderAction` y `useFocusMode`.
6. **Módulos.** Rediseñar cada `*Workspace` manteniendo sus hooks y servicios: los componentes reciben datos por props y no llaman a la API.
7. **Enlaces en Markdown.** Crear `createInlineTokenPlugin` y derivar de él `remarkCitations` y `remarkWikilinks`.

Para agregar una pantalla: incluir su entrada en `NAV_ITEMS`, renderizar su `Workspace` en `App.tsx` y crear `styles/<modulo>.css`.

---

## 5. Cómo ejecutarlo y verificarlo

```bash
cd frontend
npm install
npm run build
npm run dev
```

`npm run build` comprueba los tipos (`tsc --noEmit`) y genera la versión de producción. Con Docker, la imagen debe reconstruirse para ver los cambios:

```bash
docker compose up -d --build frontend
```

Lista de verificación manual:

- [ ] En **Notes**, cada botón de formato modifica el texto y la vista previa se actualiza al lado.
- [ ] `Ctrl+S` guarda; con cambios sin guardar, **Connections** y **Re-index** quedan deshabilitados.
- [ ] En **RAG Chat**, seleccionar una cita resalta su pasaje en **Sources**.
- [ ] En **Graph**, seleccionar un nodo abre el inspector y **Study cluster** abre **Learning** con esas notas.
- [ ] En **Learning**, el repaso y el cuestionario ocultan la navegación y permiten salir.
- [ ] En **Settings**, un formulario sin guardar conserva sus valores al cambiar de pestaña.
- [ ] A 390 px de ancho no hay desplazamiento horizontal de la página.

El frontend todavía no tiene un ejecutor de pruebas automatizadas, por lo que esta lista se revisa manualmente.
