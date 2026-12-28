# 09 — Autenticación opcional para desplegar en un servidor

> Relacionado: [planeacion.md](planeacion.md) (alcance), [01-setup-inicial.md](01-setup-inicial.md) (Docker y `.env`), [06-respaldos-y-publicacion.md](06-respaldos-y-publicacion.md) (seguridad de datos).

## 1. Qué se construyó y qué problema resuelve

En tu equipo la app no necesita login: los puertos solo escuchan en `127.0.0.1`. En un servidor, en cambio, cualquiera que conozca la URL podría leer tus notas, restaurar un respaldo encima o gastar tus API keys. Con tres variables de `.env` se activa un login de **un único usuario**:

| Variable | Por defecto | Uso |
|---|---|---|
| `AUTH_ENABLED` | `false` | `true` exige iniciar sesión. |
| `AUTH_USERNAME` | *(vacío)* | Usuario. Obligatorio si `AUTH_ENABLED=true`. |
| `AUTH_PASSWORD` | *(vacío)* | Contraseña. Obligatoria si `AUTH_ENABLED=true`. |

No hay registro, roles ni recuperación de contraseña: para cambiarla, edita `.env` y recrea el contenedor.

## 2. Cómo funciona

```text
LoginScreen ── POST /api/v1/auth/login ──► LoginUseCase
                                            ├── LoginThrottle    (máx. 10 intentos por minuto)
                                            ├── AuthCredentials  (comparación en tiempo constante)
                                            └── SessionTokenPort (HmacSessionTokens: vence en 7 días)
     ◄──────── cookie HttpOnly ─────────────┘
client.ts ── cookie (la envía el navegador) ──► CORS ─► AuthenticationMiddleware ─► routers
                                                        ├── ¿Origin confiable? si no, 403
                                                        └── ¿sesión válida?    si no, 401
```

| Capa | Archivo |
|---|---|
| Dominio | `entities/auth.py`, `ports/auth_ports.py`, `services/login_throttle.py` |
| Aplicación | `use_cases/auth.py` |
| Infraestructura | `security/hmac_session_tokens.py`, `config/settings.py` |
| Presentación | `auth_middleware.py`, `routers/auth.py`, `schemas/auth.py` |
| Frontend | `auth/` (pantalla y estado), `shared/api/session.ts` (aviso de sesión vencida), `shared/api/client.ts` (envío de la cookie) |

## 3. Por qué se diseñó así

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| **Middleware que protege todo por defecto** | Solo `/auth/status`, `/auth/login` y `/auth/logout` son públicos. Un router nuevo nace protegido, también `/docs`. Además rechaza antes de leer el cuerpo: un anónimo no puede hacer que el servidor procese un archivo de 500 MB. En las rutas públicas el cuerpo se limita a 16 KB (HTTP `413`). | `Depends()` en cada router: olvidar uno deja un agujero, y FastAPI lee el cuerpo antes de ejecutarlo. |
| **El backend no arranca si faltan credenciales** | `AUTH_ENABLED=true` sin usuario o contraseña es un error de configuración. Es mejor fallar que quedar expuesto creyendo estar protegido. | Mostrar solo una advertencia en los logs. |
| **Token firmado (HMAC), sin tabla de sesiones** | No requiere migraciones ni dependencias. La clave de firma se deriva de las credenciales con `scrypt`: las sesiones sobreviven a un reinicio y cambiar la contraseña las invalida todas. | Sesiones en PostgreSQL o una librería JWT: más piezas para un solo usuario. |
| **Token en una cookie `HttpOnly`** | JavaScript no puede leerla, así que un XSS no puede robar la sesión para usarla desde otro equipo. Es `Secure` automáticamente con HTTPS (directo o según `X-Forwarded-Proto` del proxy). | `localStorage` y cabecera `Authorization`: más simple, pero cualquier script de la página puede copiar el token. |
| **Dos barreras contra CSRF** | El navegador envía la cookie solo, por lo que otra página podría intentar usarla. `SameSite=Strict` bloquea a otros sitios; además, toda escritura con un `Origin` que no sea el propio host ni esté en `CORS_ORIGINS` recibe `403`, lo que cubre otros subdominios y puertos. | Token CSRF en cada formulario: más estado y código sin beneficio para este caso. |
| **Límite de intentos global, no por IP** | Detrás de un proxy todas las peticiones llegan con la misma IP, y `X-Forwarded-For` se puede falsificar. | Límite por IP. |

Limitaciones conocidas:

- **Sign out** borra la cookie del navegador, pero no revoca el token en el servidor. Para cerrar todas las sesiones, cambia la contraseña.
- Alguien que agote los intentos puede impedir temporalmente nuevos inicios de sesión. Las sesiones abiertas no se ven afectadas.
- El frontend y la API deben compartir el dominio principal (por ejemplo `notas.ejemplo.com` y `api.ejemplo.com`). Entre dominios distintos, `SameSite=Strict` impide enviar la cookie.
- El proxy inverso debe conservar `Host` y enviar `X-Forwarded-Proto`. Caddy lo hace por defecto; Nginx necesita `proxy_set_header` para ambos.
- Con la autenticación activa, `CORS_ORIGINS=*` impide el arranque: permitiría que cualquier subdominio lea la API con tu sesión.
- El contador vive en memoria: supone un solo proceso de Uvicorn, como en el `Dockerfile` del proyecto.

## 4. Cómo activarla

1. Edita `.env`. Usa una contraseña larga y única, y comillas simples para que Docker Compose no interprete símbolos como `$`:

   ```dotenv
   AUTH_ENABLED=true
   AUTH_USERNAME=tu_usuario
   AUTH_PASSWORD='una-frase-larga-y-unica'
   ```

2. Recrea el backend (`restart` no vuelve a leer `.env`):

   ```powershell
   docker compose up --build -d
   ```

3. Abre la app: aparece la pantalla de login. **Sign out** está en **Settings**.

## 5. Cómo desplegar en un servidor

**HTTPS es obligatorio:** sin él, la contraseña y tus notas viajan en texto plano. Conserva los puertos en `127.0.0.1` y expón solo un proxy inverso. Este ejemplo usa [Caddy](https://caddyserver.com/docs/), que obtiene el certificado automáticamente, y sirve el frontend compilado en lugar del servidor de desarrollo de Vite, que no está pensado para producción.

```bash
# 1. Levantar solo la base y el backend, y aplicar migraciones
docker compose up --build -d db backend
docker compose exec backend uv run --no-dev python -m alembic upgrade head

# 2. Compilar el frontend con la URL pública y copiarlo donde Caddy pueda leerlo
cd frontend
npm ci
VITE_API_BASE_URL=https://notas.ejemplo.com npm run build
sudo mkdir -p /var/www/second-brain
sudo cp -r dist/. /var/www/second-brain/
```

`/etc/caddy/Caddyfile`:

```caddyfile
notas.ejemplo.com {
	handle /api/* {
		reverse_proxy 127.0.0.1:8000
	}
	handle {
		root * /var/www/second-brain
		file_server
	}
}
```

Recarga con `sudo systemctl reload caddy`. Si el frontend y la API usan subdominios distintos, agrega el origen del frontend a `CORS_ORIGINS`.

## 6. Cómo verificarlo

```powershell
cd backend
uv run python -m pytest tests/unit/test_auth.py -v
```

Con la autenticación activa:

```bash
curl -i http://localhost:8000/api/v1/notes        # 401 Authentication required.
curl http://localhost:8000/api/v1/auth/status     # {"auth_required":true,"authenticated":false}
```

Las pruebas recorren todas las rutas de OpenAPI y comprueban que cada una responde `401` sin sesión, por lo que también cubren los endpoints que se agreguen después.
