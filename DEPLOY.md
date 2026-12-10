# Desplegar AverIA desde GHCR

Esta guía sirve para instalar el **backend de AverIA** en Docker y conectarle el **APK Android** de la misma release. Los comandos del servidor se ejecutan en Bash sobre Linux o Ubuntu en WSL2 con Docker Engine para Linux, Docker Compose con soporte de `up --wait` y `--wait-timeout`, `curl` y `unzip`. La arquitectura de la imagen de release es `linux/amd64`.

## 1. Obtener la versión

Abre la [página de releases](https://github.com/AverIA-dpG4/averIA/releases). Para `v1.2.0`, espera a que el workflow de publicación haya terminado y comprueba que aparecen **Source code (zip)**, **averia-v1.2.0.apk** y el enlace al paquete del backend. Descarga el ZIP en el servidor y el APK en el móvil. Si la release todavía no aparece o falta el paquete, la entrega de esa versión está pendiente.

En el servidor, usa una carpeta privada y estable para la instalación. Sustituye la ruta del ZIP por la de tu descarga. Del ZIP solo necesitas el fichero de Compose.

```bash
umask 077
mkdir -p ~/averia-deploy
cd ~/averia-deploy
unzip -p /ruta/al/averIA-1.2.0.zip '*/compose.ghcr.yaml' > compose.yaml
test -s compose.yaml
```

Para una **instalación nueva**, crea los dos ficheros siguientes. En una instalación existente, edita solo los valores que cambien. Compose usa el nombre de proyecto `averia-release`. Sus volúmenes son independientes del entorno de desarrollo y de cualquier instalación que tenga otro nombre de proyecto.

```bash
cat > .env <<'EOF'
AVERIA_IMAGE=ghcr.io/averia-dpg4/averia:v1.2.0
AVERIA_BIND_IP=127.0.0.1
AVERIA_PORT=8002
EOF
cat > averia-api.env <<'EOF'
AVERIA_ALLOWED_HOSTS=127.0.0.1,localhost
EOF
chmod 600 .env averia-api.env
docker compose config --quiet
```

`.env` selecciona la imagen y la interfaz del servidor. `averia-api.env` contiene la configuración de la aplicación. Esta configuración inicial permite comprobar el servicio, registrar una cuenta e iniciar sesión. Para generar respuestas, configura también un proveedor en el paso 3.

## 2. Descargar la imagen

Si el paquete es público, ejecuta `docker compose pull api`. Si es privado, la cuenta que descarga necesita acceso de lectura al paquete. Usa un **personal access token (classic)** de esa cuenta con **`read:packages`** y fecha de caducidad. Si la organización utiliza SSO, autoriza el token para esa organización.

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
curl -fsS http://127.0.0.1:8002/health
```

El resultado esperado es `{"status":"ok"}`. En el primer arranque el backend descarga BGE-M3, indexa el PDF y precalienta el modelo. Si tarda, abre otra terminal en la misma carpeta y ejecuta `docker compose logs -f --tail=30 api`. La primera descarga necesita Internet. Si Hugging Face limita las descargas, puedes configurar un `HF_TOKEN` de lectura en `averia-api.env`. Para ensayar sin conexión a Hugging Face después de llenar la caché, añade `HF_HUB_OFFLINE=1` y repite el comando de arranque. Las llamadas a proveedores externos siguen necesitando conectividad.

Como prueba de la API de cuentas, `curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8002/api/conversations` debe devolver **401** sin sesión. Para validar el chat completo, inicia sesión y pregunta «¿Qué significa HTM-0142 en V2.0?». Comprueba que obtienes una respuesta con una fuente que puedas abrir. Esta última comprobación sí necesita el proveedor.

## 4. Conectar un móvil físico

Instala el APK adjunto a la misma release. Para una demo HTTP usa una red de confianza y una cuenta de prueba. En producción, sirve la API mediante HTTPS con certificado válido. Los APK de distintas ejecuciones utilizan actualmente claves de firma de depuración que pueden diferir. Si Android rechaza la actualización por firma, compruébalo antes de desinstalar: la desinstalación elimina los ajustes locales de la app.

**Docker en Linux con acceso directo a la LAN.** En `.env`, cambia `AVERIA_BIND_IP` a la IP LAN del servidor. Añade esa misma IP a `AVERIA_ALLOWED_HOSTS` en `averia-api.env`, separada por coma y sin puerto. Repite `docker compose up -d --no-build --pull never --wait --wait-timeout 1800`. Autoriza TCP 8002 desde el móvil en el cortafuegos de esa interfaz. Desde el navegador del móvil abre `http://IP_DEL_SERVIDOR:8002/health`. En **URL del servidor** del APK guarda `http://IP_DEL_SERVIDOR:8002`. Pulsa **Registrarme** si necesitas una cuenta e inicia sesión.

**Docker dentro de WSL2 en modo NAT con un punto de acceso de Windows.** Conecta primero el teléfono al punto de acceso. Usa `ip -4 -o addr show dev eth0` en WSL para obtener su IP. Consulta `Get-NetIPAddress -AddressFamily IPv4` en PowerShell para identificar la IP y el alias del adaptador del punto de acceso. La IP del teléfono está en sus ajustes de Wi-Fi.

1. En `.env` usa la **IP de WSL** en `AVERIA_BIND_IP`. En `averia-api.env` incluye en `AVERIA_ALLOWED_HOSTS` los nombres de loopback, la IP de WSL y la IP del punto de acceso. Recrea con el mismo comando de arranque.
2. En **PowerShell como administrador**, ajusta estas cuatro variables a los valores actuales. Los valores del ejemplo son los observados durante la prueba del Pixel. Abre únicamente ese puerto para ese teléfono:

```powershell
$ipWSL = '172.26.208.14'
$ipPunto = '192.168.137.1'
$ipMovil = '192.168.137.20'
$interfaz = 'Wi-Fi 4'
curl.exe -fsS -H "Host: ${ipPunto}:8002" "http://${ipWSL}:8002/health"
New-NetFirewallRule -Name 'AverIA-Pixel-Demo-8002' -DisplayName 'AverIA demo 8002' `
  -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8002 `
  -InterfaceAlias $interfaz -LocalAddress $ipPunto -RemoteAddress $ipMovil
netsh interface portproxy add v4tov4 listenaddress=$ipPunto listenport=8002 connectaddress=$ipWSL connectport=8002
curl.exe -fsS "http://${ipPunto}:8002/health"
```

3. Abre `http://IP_DEL_PUNTO:8002/health` **desde el teléfono**. Guarda en el APK `http://IP_DEL_PUNTO:8002`, sin `/health` ni `/api`. Un `400 Invalid host header` indica que falta esa IP en `AVERIA_ALLOWED_HOSTS`. Si funciona desde WSL pero el móvil agota el tiempo, revisa el reenvío, la regla y la IP que ha recibido el teléfono.
4. Al terminar, en la misma sesión de PowerShell, cierra el acceso:

```powershell
netsh interface portproxy delete v4tov4 listenaddress=$ipPunto listenport=8002
Remove-NetFirewallRule -Name 'AverIA-Pixel-Demo-8002'
```

## 5. Parar, reanudar y actualizar

`docker compose down` detiene el backend y conserva los volúmenes del proyecto. `estado` guarda la base de datos, los documentos añadidos y el índice. `modelos` guarda la caché de Hugging Face. Para reanudar, usa el mismo directorio, el mismo nombre de proyecto y el comando de arranque del paso 3. La opción `down -v` elimina los volúmenes.

Antes de actualizar, detén el backend y guarda una copia de seguridad del volumen de estado. Cambia `AVERIA_IMAGE` al tag o digest elegido, descarga la imagen, arranca y repite las comprobaciones de salud, sesión y chat. Conserva la referencia anterior y la copia del estado para poder recuperar ambos.

## Qué se ha ensayado para la demo

- **Descarga privada.** En WSL se construyó la imagen del backend de la combinación del PR con `main` (`b5fb86e`). Un registro desechable en loopback devolvió HTTP 401 al cliente anónimo. Con credenciales efímeras, `docker login --password-stdin` y `docker compose pull api` recuperaron la imagen con el mismo identificador que la original. El permiso de la cuenta de presentación se comprueba repitiendo el paso 2 contra GHCR una vez publicado el paquete.
- **Arranque y persistencia.** Con el Compose de esta guía, un volumen de estado nuevo y una copia de la caché BGE-M3, el servicio alcanzó `healthy` sin volver a descargar el modelo. Se obtuvo `200` en `/health`, `401` al consultar conversaciones sin sesión y `201` al registrar una cuenta de prueba. Tras `docker compose down` y un nuevo arranque, la misma cuenta inició sesión y consultó sus conversaciones con `200`. La generación con un proveedor queda para la prueba de chat del paso 3.
- **Compilación.** En el [ensayo de Actions del PR #16](https://github.com/AverIA-dpG4/averIA/actions/runs/48551182773), los runners de GitHub compilaron Android y Docker. La publicación se reservó al evento de release.
- **Red del teléfono.** En la prueba física previa, el Pixel accedió a AverIA a través del punto de acceso de Windows y del reenvío a WSL2 descritos en el paso 4. Se cerraron el puerto y la regla al terminar. Para probar el APK definitivo hay que repetir el acceso desde el teléfono, iniciar sesión y abrir una conversación.
