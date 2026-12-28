# Cómo contribuir

Para cambios grandes, abre primero un issue y acordemos el enfoque.

## Preparar el cambio

1. Haz un fork y crea una rama desde `main`.
2. Lee [AGENTS.md](AGENTS.md): define la arquitectura hexagonal, el tipado y las pruebas que se esperan.
3. Incluye las pruebas y la documentación de `docs/` en el mismo cambio.
4. Usa [Conventional Commits](https://www.conventionalcommits.org/es/), por ejemplo `fix(chat): ...`.

El código, los commits y los textos de la interfaz van en inglés; la documentación, en español neutral.

## Comprobar antes del pull request

No necesitas Docker, PostgreSQL ni un modelo de IA.

```powershell
cd backend
uv sync
uv run ruff check .
uv run python -m pytest -q

cd ..\frontend
npm ci
npm test
npm run build
```

GitHub ejecuta estas mismas comprobaciones y busca claves en todo el historial.

## Datos privados

Nunca incluyas `.env`, API keys, notas personales ni contenido de `data/`. Usa datos inventados en pruebas y capturas. Si publicas una clave por error, **revócala primero**: borrarla en otro commit no la quita del historial.

## Licencia

Al contribuir aceptas que tu aporte se publique bajo [AGPL-3.0](LICENSE). Las vulnerabilidades se reportan según [SECURITY.md](SECURITY.md).
