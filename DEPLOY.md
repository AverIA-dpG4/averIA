# Desplegar AverIA desde GHCR

Esta guía sirve para instalar el **backend de AverIA `v1.4.0`** en Docker y conectarle el **APK Android** de esa misma versión. Los comandos del servidor se ejecutan en Bash sobre Linux o Ubuntu en WSL2 con Docker Engine para Linux, Docker Compose con soporte de `up --wait` y `--wait-timeout`, `curl` y `unzip`. La arquitectura de la imagen de release es `linux/amd64`.

## 1. Descargar `compose.ghcr.yaml` y guardarlo como `compose.yaml`

El objetivo es tener `~/averia-deploy/compose.yaml` en el servidor. Abre [la release `v1.4.0`](https://github.com/AverIA-dpG4/averIA/releases/tag/v1.4.0). Empieza cuando el flujo **Entrega de AverIA** haya finalizado, **Assets** muestre `averia-v1.4.0.apk` y las notas enlacen la imagen `ghcr.io/averia-dpg4/averia:v1.4.0`. El tag y el ZIP de código pueden aparecer antes que esos artefactos.

Descarga **Source code (zip)** para extraer `compose.ghcr.yaml` y guarda el APK de la misma release para el paso 4. Sustituye la ruta del ZIP por la de tu descarga.

```bash
umask 077
mkdir -p ~/averia-deploy
cd ~/averia-deploy
unzip -p /ruta/al/averIA-1.4.0.zip '*/compose.ghcr.yaml' > compose.yaml
test -s compose.yaml
```

Para una **instalación nueva**, crea los dos ficheros siguientes. En una instalación existente, edita solo los valores que cambien. Compose usa el nombre de proyecto `averia-release`. Sus volúmenes son independientes del entorno de desarrollo y de cualquier instalación que tenga otro nombre de proyecto.

```bash
cat > .env <<'EOF'
AVERIA_IMAGE=ghcr.io/averia-dpg4/averia:v1.4.0
AVERIA_BIND_IP=127.0.0.1
AVERIA_PORT=8002
EOF
cat > averia-api.env <<'EOF'
AVERIA_ALLOWED_HOSTS=127.0.0.1,localhost
EOF
chmod 600 .env averia-api.env
docker compose config --quiet
```

`.env` selecciona la imagen, la interfaz y el puerto publicados en el servidor. Si `8002` ya está ocupado, cambia `AVERIA_PORT` en `.env`; el puerto interno de la API sigue siendo `8002`. Mantén `AVERIA_BIND_IP=127.0.0.1` si vas a poner delante un proxy HTTPS en el mismo host. `averia-api.env` contiene la configuración de la aplicación. Esta configuración inicial permite comprobar el servicio, registrar una cuenta e iniciar sesión. Para generar respuestas, configura también un proveedor en el paso 3.

## 2. Descargar la imagen

Para esta entrega, cuenta con que el paquete de GHCR es privado. La cuenta que ejecuta la descarga necesita acceso de lectura al paquete; entrar al repositorio o ver la release no lo garantiza. Usa un **personal access token (classic)** de esa cuenta con **`read:packages`** y fecha de caducidad. Si la organización utiliza SSO, autoriza el token para esa organización. Verifica estas condiciones también con la cuenta del destinatario.

En el host Docker, usa el almacén de credenciales de Docker cuando esté disponible. Estos comandos piden el token sin mostrarlo ni incluirlo en el historial:

```bash
set +x
read -rp 'Usuario de GitHub con acceso al paquete: ' gh_user
read -rsp 'Token de lectura de GHCR: ' gh_pat
printf '\n'
printf '%s' "$gh_pat" | docker login ghcr.io --username "$gh_user" --password-stdin
unset gh_pat
docker compose pull api
```

Si tu sistema de despliegue ya entrega el secreto como **fichero de solo lectura al proceso que hace el pull**, sustituye el bloque de login por `docker login ghcr.io --username "$gh_user" --password-stdin < /ruta/protegida/ghcr-read-token`. Docker necesita autenticarse **antes** de crear el contenedor. Por eso el token de GHCR se queda en el host o en el despliegue, fuera de `averia-api.env` y de los secretos montados en la API. Sin un almacén de credenciales, Docker puede guardar el login codificado en su configuración. Para una prueba puntual, usa `docker logout ghcr.io` después del pull si ese usuario del host ya no necesita la sesión. La imagen descargada seguirá disponible. [Autenticación en GHCR](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) · [Credenciales de Docker](https://docs.docker.com/reference/cli/docker/login/)

Para registrar exactamente qué has desplegado, guarda el digest devuelto:

```bash
docker image inspect "$(docker compose config --images)" --format '{{range .RepoDigests}}{{println .}}{{end}}'
```

Para repetir el despliegue con el mismo contenido, puedes usar en `AVERIA_IMAGE` la referencia completa `ghcr.io/averia-dpg4/averia@sha256:…` que haya mostrado Docker.

## 3. Arrancar y comprobar la aplicación

Para habilitar el chat, edita `averia-api.env` con **una** de estas configuraciones. Las claves del proveedor se guardan en el host con permisos de lectura restringidos. Quien administra Docker puede leer el entorno del contenedor.

| Proveedor | Valores que necesita el backend |
|---|---|
| Ollama | `AVERIA_LLM_PROVIDER=ollama`, `AVERIA_OLLAMA_URL=http://ollama:11434` y `AVERIA_OLLAMA_MODEL=qwen2.5:7b`. La URL del ejemplo supone que Ollama está en la misma red Docker con el nombre `ollama` y que ese modelo ya está descargado. Si lo ejecutas en otro equipo, usa su URL alcanzable desde la API. |
| Groq | `AVERIA_LLM_PROVIDER=groq` y `GROQ_API_KEY` con la clave del proveedor. |
| Gemini | `AVERIA_LLM_PROVIDER=gemini` y `GEMINI_API_KEY` con la clave del proveedor. |

```bash
docker compose up -d --no-build --pull never --wait --wait-timeout 1800
docker compose ps
publicacion=$(docker compose port api 8002)
curl -fsS "http://$publicacion/health"
```

El resultado esperado es `{"status":"ok"}`. En el primer arranque el backend puede descargar BGE-M3 e indexar la documentación base. Precalienta el modelo de búsqueda al arrancar si `AVERIA_WARM_EMBEDDINGS=1`. Si tarda, abre otra terminal en la misma carpeta y ejecuta `docker compose logs -f --tail=30 api`. La primera descarga necesita Internet. Si Hugging Face limita las descargas, puedes configurar un `HF_TOKEN` de lectura en `averia-api.env`. Para ensayar sin conexión a Hugging Face después de llenar la caché, añade `HF_HUB_OFFLINE=1` y repite el comando de arranque. Las llamadas a proveedores externos siguen necesitando conectividad.

Como prueba de la API de cuentas, `curl -sS -o /dev/null -w '%{http_code}\n' "http://$publicacion/api/conversations"` debe devolver **401** sin sesión. Para validar el chat completo, inicia sesión y pregunta «¿Qué significa HTM-0142 en V2.0?». Comprueba que obtienes una respuesta con una fuente que puedas abrir. Esta última comprobación sí necesita el proveedor.

## 4. Conectar un móvil físico

Instala el APK `averia-v1.4.0.apk` de la misma release. **El APK de release necesita HTTPS con un certificado válido, también para la demo.** El manifiesto de Android bloquea el tráfico HTTP; `AVERIA_ALLOW_LOCAL_HTTP` no cambia ese bloqueo. No uses `localhost`, `10.0.2.2` ni la IP local de WSL como dirección del servidor en el teléfono.

1. Deja el backend en loopback y conecta ese puerto a un proxy HTTPS autorizado o a [Tailscale Serve en una red privada](README.md#conexión-con-un-servidor-remoto). Usa el valor de `AVERIA_PORT` como destino del proxy si has cambiado el puerto local. Con WSL2, verifica que el proxy puede llegar al backend; no reenvíes el HTTP de la API directamente al móvil.
2. Si el proxy conserva el nombre público de la petición, añade ese nombre DNS a `AVERIA_ALLOWED_HOSTS` en `averia-api.env`, sin esquema ni puerto. Conserva los valores de loopback y vuelve a arrancar con el comando del paso 3.
3. En el navegador del teléfono, comprueba `https://NOMBRE_DEL_SERVIDOR/health` (incluye el puerto HTTPS si no es el predeterminado). Cuando responda `{"status":"ok"}`, pega la misma URL base, sin `/health` ni `/api`, en **URL del servidor**. Inicia sesión con una cuenta de prueba, abre un chat y comprueba que puedes abrir una fuente citada.

Los APK de distintas ejecuciones utilizan actualmente claves de firma de depuración que pueden diferir. Si Android rechaza la actualización, verifica la procedencia y la firma antes de plantearte desinstalar: la desinstalación elimina los ajustes locales de la app.

## 5. Parar, reanudar y actualizar

`docker compose down` detiene el backend y conserva los volúmenes del proyecto. `estado` guarda la base de datos, los documentos añadidos y el índice. `modelos` guarda la caché de Hugging Face. Para reanudar, usa el mismo directorio, el mismo nombre de proyecto y el comando de arranque del paso 3. La opción `down -v` elimina los volúmenes.

Antes de actualizar, detén el backend y guarda una copia de seguridad del volumen de estado. Cambia `AVERIA_IMAGE` al tag o digest elegido, descarga la imagen, arranca y repite las comprobaciones de salud, sesión y chat. Conserva la referencia anterior y la copia del estado para poder recuperar ambos.

## Ensayos previos y comprobaciones de `v1.4.0`

Los siguientes ensayos corresponden a versiones anteriores. No certifican la descarga, la compilación ni la conexión del APK `v1.4.0`.

- **Descarga privada.** En WSL se construyó la imagen del backend de la combinación del PR con `main` (`b5fb86e`). Un registro desechable en loopback devolvió HTTP 401 al cliente anónimo. Con credenciales efímeras, `docker login --password-stdin` y `docker compose pull api` recuperaron la imagen con el mismo identificador que la original. El permiso de la cuenta de presentación se comprueba repitiendo el paso 2 contra GHCR una vez publicado el paquete.
- **Arranque y persistencia.** Con el Compose de esta guía, un volumen de estado nuevo y una copia de la caché BGE-M3, el servicio alcanzó `healthy` sin volver a descargar el modelo. Se obtuvo `200` en `/health`, `401` al consultar conversaciones sin sesión y `201` al registrar una cuenta de prueba. Tras `docker compose down` y un nuevo arranque, la misma cuenta inició sesión y consultó sus conversaciones con `200`. La generación con un proveedor queda para la prueba de chat del paso 3.
- **Compilación.** En el [ensayo de Actions del PR #16](https://github.com/AverIA-dpG4/averIA/actions/runs/48551182773), los runners de GitHub compilaron Android y Docker. La publicación se reservó al evento de release.
- **Red del teléfono.** La prueba previa del Pixel utilizó un punto de acceso de Windows y reenvío a WSL2. No verifica el APK `v1.4.0` por HTTPS. Antes de entregar, repite el paso 4 con el APK definitivo y el teléfono de la demo.
