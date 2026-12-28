# Política de seguridad

## Cómo reportar una vulnerabilidad

No abras un issue público. Usa **Security → Report a vulnerability** en este repositorio: el reporte solo lo ve quien lo mantiene.

Incluye los pasos para reproducir el problema, qué permite hacer y la versión o commit donde lo encontraste. No adjuntes claves reales ni notas personales.

Es un proyecto personal, sin plazos de respuesta garantizados. Solo recibe correcciones la rama `main`.

## Qué debes saber al usar la aplicación

- **Está pensada para uso local.** Los puertos solo escuchan en `127.0.0.1` y el login está desactivado por defecto. Antes de exponerla, activa el login y usa HTTPS: [docs/09-autenticacion.md](docs/09-autenticacion.md).
- **Las API keys se guardan sin cifrar** en `.env` o en `data/settings.json`. Git ignora ambos archivos, pero cualquiera con acceso a tu equipo puede leerlos.
- **Un proveedor en la nube recibe parte de tus notas.** Si eliges OpenAI o NVIDIA NIM, se le envían los fragmentos que necesita para indexar o responder. Con LM Studio, nada sale de tu equipo.
- **Los respaldos `.zip` contienen tus notas sin cifrar.** No incluyen `.env`, `data/settings.json` ni API keys.
