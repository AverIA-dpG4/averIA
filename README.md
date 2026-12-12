<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="src/lib/assets/icon/AverIA-Icon-Dark.png">
    <img alt="Icono de AverIA" src="src/lib/assets/icon/AverIA-Icon-Light.png" width="104" height="104">
  </picture>
</p>

<h1 align="center">AverIA</h1>
<p align="center"><strong>Encuentra en el manual la respuesta a una avería y comprueba de dónde sale.</strong></p>

AverIA es un asistente de consulta para talleres. Puedes escribir una pregunta, un código de avería o el nombre de un componente del vehículo de demostración **ThermoDrive HTM-240**. La aplicación busca fragmentos de la documentación técnica según la versión del vehículo y los usa para preparar una respuesta. Desde el chat puedes abrir la página citada y leerla en el PDF original.

AverIA ayuda a localizar y contrastar información. No sustituye el diagnóstico del profesional, el manual del fabricante ni los procedimientos de seguridad del taller. Si la respuesta y el documento no coinciden, usa la fuente original.

## Índice

- [Empezar en el taller](#empezar-en-el-taller)
- [Usar la aplicación](#usar-la-aplicación)
- [Gestionar documentos](#gestionar-documentos)
- [Instalar el servidor](#instalar-el-servidor)
  - [A. Docker local con Gemini o Groq](#a-docker-local-con-gemini-o-groq)
  - [B. Docker local con Ollama](#b-docker-local-con-ollama)
  - [C. Cliente local y servidor con Gemini o Groq](#c-cliente-local-y-servidor-con-gemini-o-groq)
  - [D. Cliente local y servidor con Ollama](#d-cliente-local-y-servidor-con-ollama)
  - [Otras opciones para el servidor](#otras-opciones-para-el-servidor)
- [Instalar el cliente por sistema](#instalar-el-cliente-por-sistema)
- [Comprobar, actualizar y resolver problemas](#comprobar-actualizar-y-resolver-problemas)
- [Estructura del repositorio](#estructura-del-repositorio)

## Empezar en el taller

Si alguien ya instaló el servidor, **no necesitas Docker, Python ni una clave de Gemini o Groq**. Solo necesitas la aplicación y la dirección que te dé el responsable de la instalación.

1. En Android, descarga el APK de confianza que te facilite tu organización. Si tienes permiso para consultar [Releases](https://github.com/AverIA-dpG4/averIA/releases), descarga el APK de la versión indicada en **Assets**. Para `v1.4.0`, el APK esperado es `averia-v1.4.0.apk`. Descárgalo cuando aparezca en [Assets de `v1.4.0`](https://github.com/AverIA-dpG4/averIA/releases/tag/v1.4.0). El ZIP **Source code** contiene el código, no el instalador. En escritorio, si no te entregan una aplicación ya compilada, sigue [la preparación del cliente](#instalar-el-cliente-por-sistema).
2. Abre AverIA. En la pantalla inicial, pulsa **URL del servidor**, pega la dirección completa (por ejemplo, `https://averia.example.org`) y pulsa **Guardar**. No añadas `/health` ni `/api`. Si tu organización usa una VPN, conéctala antes.
3. Pulsa **¿No tienes cuenta? Registrarme** o inicia sesión si ya tienes una cuenta para ese servidor. La contraseña nueva debe tener al menos ocho caracteres.
4. Abre **Nueva conversación**, selecciona la versión del vehículo si la conoces y escribe la primera consulta.

**¿No tienes dirección del servidor?** Ve a [Instalar el servidor](#instalar-el-servidor) o pide a la persona que gestione los equipos del taller que lo configure. El APK no contiene un servidor propio.

## Usar la aplicación

- **Preguntar.** Elige **V1.0**, **V1.1**, **V2.0** o **Todas** al abrir la conversación. Ejemplo: «¿Qué significa el código HTM-0142 en V2.0?». Si te pide la versión, puedes contestar «V2.0» en el mismo chat. También puedes iniciar una consulta desde las preguntas sugeridas.
- **Verificar.** Despliega **Fuentes técnicas** debajo de la respuesta y pulsa **Abrir PDF** para consultar la página citada. Si el responsable retira o sustituye un documento, puede que una cita antigua ya no abra su PDF. Revisa siempre los valores y las instrucciones de seguridad en el manual.
- **Volver a un chat.** Ábrelo en el historial. En **Opciones de conversación** puedes **Renombrar** o **Eliminar**. Eliminar lo retira de tu historial; no equivale a borrar el registro de auditoría. Debajo de cada respuesta puedes marcarla como útil (👍) o poco útil (👎) y dejar un comentario opcional. Puedes editar o quitar el comentario más adelante; la valoración se conserva al volver a abrir la conversación.
- **Cambiar de servidor o cerrar sesión.** En **Perfil y ajustes** encontrarás ambas opciones. Al cambiar de servidor, vuelve a iniciar sesión: las cuentas y el historial pertenecen al servidor donde se crearon. **Usar valor de compilación** recupera la dirección original de esa instalación.

## Gestionar documentos

Esta sección requiere una cuenta de administrador. Los usuarios de taller no necesitan este permiso.

1. Abre **Administración → Documentos → Añadir PDF**. Elige un PDF autorizado y con texto seleccionable, de hasta 20 MiB. El reconocimiento de texto de imágenes (OCR) no está habilitado. Para que el filtro por versión funcione, respeta la identificación, revisión y formato del corpus; subir un PDF arbitrario no garantiza que quede clasificado correctamente.
2. Espera a que aparezca en la lista con sus fragmentos. Busca una referencia identificable desde un chat de prueba y revisa que la cita abre la página esperada.
3. En **Opciones del PDF** puedes **Abrir PDF**, **Sustituir PDF** o **Eliminar PDF**. Usa **Sustituir** para actualizar un documento añadido y comprueba la revisión en una consulta nueva. El documento base no se administra desde esa lista.
4. **Auditoría de conversaciones** permite revisar los registros desde una cuenta autorizada. Define quién puede consultarlos y durante cuánto tiempo se conservan.

Para conceder el permiso inicial, registra primero al usuario desde AverIA. Después, solo quien opere ese servidor debe ejecutar, desde la raíz y con los mismos archivos Compose usados para arrancar:

```bash
docker compose exec -T api python -m src.auth_routes admin@example.org
```

Sustituye el correo de ejemplo por el de la cuenta registrada. La persona deberá cerrar e iniciar sesión. En la variante Ollama con dos archivos Compose, añade al comando `-f compose.yaml -f compose.ollama.yaml` tras `docker compose`; con GHCR usa `-f compose.ghcr.yaml`.

## Instalar el servidor

El servidor aloja las cuentas, conversaciones e índice. Extrae y busca localmente; el generador de respuestas puede ser una API externa o un modelo instalado con Ollama. El cliente se conecta **al servidor AverIA**, nunca directamente al proveedor ni a Ollama.

| Modalidad | Dónde corre el backend | Dónde se genera la respuesta |
| --- | --- | --- |
| [A](#a-docker-local-con-gemini-o-groq) | En el propio ordenador, con Docker | En Gemini o Groq |
| [B](#b-docker-local-con-ollama) | En el propio ordenador, con Docker | En Ollama del mismo ordenador |
| [C](#c-cliente-local-y-servidor-con-gemini-o-groq) | En un servidor remoto | En Gemini o Groq |
| [D](#d-cliente-local-y-servidor-con-ollama) | En un servidor remoto | En Ollama del servidor |

**Antes de empezar.** Instala Git, [Docker con Compose](https://docs.docker.com/compose/install/) y `curl` en la máquina que vaya a alojar la API. Compose debe aceptar `up --wait`. En Windows, usa Docker Desktop con integración WSL 2 y ejecuta los comandos de servidor en Bash dentro de WSL. En macOS, usa Docker Desktop. La imagen precompilada de este proyecto se genera para Linux amd64; en otras arquitecturas valida la construcción desde código o usa un servidor compatible.

En los métodos desde código, descarga la versión `v1.4.0`. Si tienes acceso al repositorio, clona ese tag para que el código coincida con esta guía. Si ya hay un `.env`, el último comando lo conserva:

```bash
git clone --branch v1.4.0 --depth 1 https://github.com/AverIA-dpG4/averIA.git
cd averIA
test -f .env || (umask 077; cp .env.example .env)
```

Si tu organización te entrega un ZIP del código en lugar de acceso a Git, descomprímelo, entra en la carpeta y ejecuta solo la última línea. Arranca únicamente una modalidad por puerto. La primera puesta en marcha descarga el modelo de búsqueda BGE-M3 si no está en caché, e indexa la documentación base. No borres volúmenes para solucionar una espera inicial. En Compose, `AVERIA_PORT` cambia el puerto en el servidor (por defecto `8002`); el puerto interno de la API sigue siendo `8002`. Usa la dirección publicada que indique `docker compose port api 8002`, con los mismos archivos `-f` del arranque.

**Datos y privacidad.** Usa únicamente documentos y consultas que estés autorizado a procesar. Con Gemini o Groq, el proveedor externo recibe la consulta, contexto y fragmentos recuperados que se usan para la respuesta; elige Ollama cuando esos datos deban permanecer en tu infraestructura. Revisa el acceso a la máquina y a las copias de seguridad incluso con Ollama. Nunca compartas `.env` ni guardes la clave en Flutter. Para redistribuir un ZIP, un repositorio o una imagen verifica por separado los permisos del software, los recursos y los PDFs incluidos; el acceso al material no autoriza a publicarlo.

### A. Docker local con Gemini o Groq

En `.env`, selecciona **uno** de estos proveedores e introduce una clave válida en ese archivo:

| Proveedor | Ajustes |
| --- | --- |
| Gemini | `AVERIA_LLM_PROVIDER=gemini`, `GEMINI_API_KEY` y `AVERIA_GEMINI_MODEL` con un identificador habilitado en tu cuenta. Consulta [modelos de Gemini](https://ai.google.dev/gemini-api/docs/models) y [sus condiciones](https://ai.google.dev/gemini-api/terms). |
| Groq | `AVERIA_LLM_PROVIDER=groq`, `GROQ_API_KEY` y `AVERIA_GROQ_MODEL` con un identificador habilitado en tu cuenta, como el ejemplo de `.env.example` si sigue disponible. Consulta [modelos de Groq](https://console.groq.com/docs/models). |

```bash
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 1800 api
publicacion=$(docker compose port api 8002)
curl -fsS "http://$publicacion/health"
```

Cuando veas `{"status":"ok"}`, abre [el cliente](#instalar-el-cliente-por-sistema) en ese ordenador. En Linux, si ya tienes Flutter, `bash start.sh --build` es un atajo para configurar el proveedor, preparar el backend y abrir el cliente en una sola terminal. `bash start.sh --configure` vuelve a preguntar por el proveedor. En una instalación ya construida, el siguiente arranque normalmente no necesita `--build`.

### B. Docker local con Ollama

Esta variante añade un contenedor de Ollama sin publicar su puerto. Crea un archivo local `compose.ollama.yaml` junto a `compose.yaml`:

```yaml
services:
  ollama:
    image: ollama/ollama
    restart: unless-stopped
    volumes:
      - ollama_models:/root/.ollama

volumes:
  ollama_models:
```

En `.env`, añade o sustituye:

```dotenv
AVERIA_LLM_PROVIDER=ollama
AVERIA_OLLAMA_URL=http://ollama:11434
AVERIA_OLLAMA_MODEL=qwen2.5:7b
```

Arranca Ollama, descarga el modelo y levanta AverIA. Usa el mismo nombre de modelo en los dos sitios:

```bash
docker compose -f compose.yaml -f compose.ollama.yaml up -d ollama
docker compose -f compose.yaml -f compose.ollama.yaml exec -T ollama ollama pull qwen2.5:7b
docker compose -f compose.yaml -f compose.ollama.yaml up -d --build --wait --wait-timeout 1800 api
publicacion=$(docker compose -f compose.yaml -f compose.ollama.yaml port api 8002)
curl -fsS "http://$publicacion/health"
```

Abre [el cliente](#instalar-el-cliente-por-sistema) en el ordenador. Esta plantilla usa CPU salvo que configures y verifiques GPU. Una vez descargados BGE-M3 y el modelo de Ollama, la generación no necesita una API externa. Para operar sin Internet, conserva ambas cachés, verifica la instalación desconectada y usa `HF_HUB_OFFLINE=1` después de que BGE-M3 esté disponible.

### C. Cliente local y servidor con Gemini o Groq

1. Ejecuta los pasos de [A](#a-docker-local-con-gemini-o-groq) **en el servidor**, no en el equipo del taller.
2. Mantén la API escuchando en el propio servidor y habilita [una conexión privada con HTTPS](#conexión-con-un-servidor-remoto), o usa el túnel SSH opcional si el cliente es de escritorio.
3. En el ordenador o móvil del taller instala **solo el cliente**. Introduce la dirección del servidor. La clave del proveedor nunca va en el cliente.

### D. Cliente local y servidor con Ollama

1. Ejecuta los pasos de [B](#b-docker-local-con-ollama) **en el servidor**. En Linux con una GPU compatible, consulta la [guía de Ollama para Docker](https://docs.ollama.com/docker) y la [configuración de GPU de Compose](https://docs.docker.com/compose/how-tos/gpu-support/). Comprueba con `ollama ps` dentro del servicio que el modelo usa el acelerador; tener una GPU no implica que esté asignada al contenedor.
2. Conecta [el cliente al servidor remoto](#conexión-con-un-servidor-remoto). El dispositivo del taller no instala Ollama ni descarga el modelo.
3. Si Ollama ya está instalado nativamente en ese servidor Linux y escucha en `127.0.0.1:11434`, puedes reutilizarlo sin abrir el puerto. Usa `AVERIA_OLLAMA_URL=http://127.0.0.1:11434` en `.env` y, **en lugar** de los dos contenedores de B, guarda este archivo adicional como `compose.ollama-host.yaml`:

   ```yaml
   services:
     api:
       network_mode: host
       ports: !reset []
       command:
         - sh
         - -c
         - >-
           python -m src.main index --if-needed &&
           exec python -m uvicorn src.api:app --host 127.0.0.1 --port 8002 --workers 1
   ```

   Solo para Docker Engine en Linux y [Compose compatible con `!reset`](https://docs.docker.com/reference/compose-file/merge/). El puerto `8002` debe estar libre en el anfitrión. Comprueba el modelo e inicia:

   ```bash
   ollama pull qwen2.5:7b
   docker compose -f compose.yaml -f compose.ollama-host.yaml config --quiet
   docker compose -f compose.yaml -f compose.ollama-host.yaml up -d --build --wait --wait-timeout 1800 api
   curl -fsS http://127.0.0.1:8002/health
   ```

   Usa esa misma combinación de `-f` para conceder permisos, ver logs o detener el servicio. No expongas el puerto de Ollama para conectar el móvil: el móvil solo necesita AverIA.

#### Conexión con un servidor remoto

Usa un proxy HTTPS autorizado por tu organización o una red privada con [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve). Para Serve, con Tailscale operativo en el servidor y los dispositivos autorizados:

1. Verifica primero `/health` en la dirección local donde escucha la API. Los comandos siguientes usan `127.0.0.1:8002`; si has cambiado `AVERIA_PORT` en Compose, sustituye `8002` por el puerto publicado. Ejecuta `tailscale serve status`. Si la ruta ya existe, reutilízala. Si no existe y el puerto HTTPS está libre, ejecuta en el servidor:

   ```bash
   sudo tailscale serve --bg --https=8443 http://127.0.0.1:8002
   tailscale serve status
   ```

2. Usa la URL exacta que devuelve el comando. Si el proxy reenvía ese nombre DNS a la API, añádelo a `AVERIA_ALLOWED_HOSTS` sin `https://` ni puerto y conserva los valores anteriores. Haz lo mismo si recibes `400 Invalid host header`. Aplica de nuevo el mismo comando Compose de arranque. Las instalaciones desde código usan `.env`; la imagen publicada usa `averia-api.env`.
3. Desde el dispositivo que vaya a usar AverIA, comprueba la URL de Serve con `/health` al final. Introduce después la URL base en **URL del servidor**. Autoriza en la red privada solo a los usuarios previstos. No uses Funnel para un despliegue privado.

**Alternativa de escritorio: túnel SSH.** Si ya tienes acceso SSH autorizado al servidor, deja abierto el túnel. Cambia el último `8002` si el puerto publicado en el servidor es otro:

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18002:127.0.0.1:8002 usuario@servidor
```

Desde otra terminal, comprueba `curl -fsS http://127.0.0.1:18002/health`. Usa `http://127.0.0.1:18002` en un cliente debug, o como valor de compilación del cliente de escritorio cuando HTTP solo está permitido por loopback. El túnel deja de estar disponible al cerrar SSH. En un teléfono físico, `127.0.0.1` apunta al propio móvil: usa la dirección HTTPS del servidor en su lugar.

### Otras opciones para el servidor

**Imagen de `v1.4.0` en GHCR.** La referencia esperada es `ghcr.io/averia-dpg4/averia:v1.4.0`. Úsala cuando la publicación haya terminado, las notas de [la release](https://github.com/AverIA-dpG4/averIA/releases/tag/v1.4.0) enlacen el paquete y hayas comprobado que tu cuenta puede descargarlo. Para esta entrega, cuenta con que GHCR requiere **permiso de lectura del paquete y autenticación en Docker**; el acceso al repositorio o a las notas de la release no garantiza ese permiso. La imagen es para Linux amd64. Sigue [la guía de despliegue de GHCR](DEPLOY.md) para descargar la imagen, configurar el proveedor y conectar el móvil por HTTPS.

**Sin Docker, para desarrollo.** Con Python 3.12 y `curl` en Linux, prepara el mismo `.env` y ejecuta `bash start.sh --local --backend-only` desde la raíz. El script instala dependencias en `.venv312`, prepara el índice y deja la API en la terminal. Si Ollama está instalado en ese mismo equipo sin contenedor, usa `http://127.0.0.1:11434`. Esta variante no usa los volúmenes Docker: no esperes las mismas cuentas o conversaciones sin migrar los datos.

## Instalar el cliente por sistema

Si te han dado una aplicación y una URL, usa directamente [Empezar en el taller](#empezar-en-el-taller). Lo siguiente es para quien prepara la instalación. Para reproducir la compilación, usa **Flutter 3.50.0**, la misma versión que fijan los flujos de GitHub. Para Android, el flujo también usa **Java 21**; el backend se ejecuta con **Python 3.12**. El mínimo declarado en `pubspec.yaml` no garantiza que otra versión del SDK acepte el fichero de dependencias bloqueadas. Si falla la resolución, comprueba primero `flutter --version`; no regeneres el lockfile para instalar una release.

| Sistema | Estado del destino en esta revisión del código |
| --- | --- |
| Linux | Destino de escritorio incluido; compila desde código. |
| Android | Destino incluido; el flujo de release prepara APK cuando se completa correctamente. |
| Windows | Destino regenerable con Flutter; no se incluye un instalador Windows ni se presupone validación en equipo real. |
| macOS | Destino regenerable con Flutter; no se incluye un DMG ni se presupone validación en equipo real. |
| iOS y navegador | No son destinos de entrega de este repositorio. |

### Linux

Prepara [Flutter para Linux](https://docs.flutter.dev/platform-integration/linux/setup). Para seleccionar PDFs, instala `zenity` o `kdialog`. En una copia del código y con el servidor ya iniciado:

```bash
cd src/lib
flutter pub get --enforce-lockfile
flutter run -d linux
```

Para compilar un ejecutable: `flutter build linux --release`. Distribuye el directorio `bundle` completo que muestra Flutter, no solo el binario. Sin una dirección HTTPS remota, el destino de escritorio compilado es `http://127.0.0.1:8002` por defecto. Si necesitas otro puerto local en release, pasa `--dart-define=AVERIA_API_URL=http://127.0.0.1:TU_PUERTO` al compilar y después elige **Usar valor de compilación** si había una dirección guardada.

### Android

- **Teléfono físico:** usa un APK de confianza, habilita la instalación desde esa aplicación solo si Android la pide y retira el permiso cuando termines. Usa HTTPS en la red autorizada. Que se instale el APK no prueba que pueda llegar al servidor.
- **Desde código:** prepara el [SDK de Android para Flutter](https://docs.flutter.dev/platform-integration/android/setup) y ejecuta:

  ```bash
  cd src/lib
  flutter doctor
  flutter pub get --enforce-lockfile
  flutter build apk --release
  ```

  El APK se genera en `src/lib/build/app/outputs/flutter-apk/app-release.apk`, visto desde la raíz. La configuración actual de Gradle usa firma de depuración también en release; no se presenta como distribución de producción. Una actualización sobre una instalación existente requiere que ambas se firmen con la misma clave.
- **Emulador oficial:** `flutter devices`, luego `flutter run -d ID_DEL_EMULADOR` desde `src/lib`. En debug, `http://10.0.2.2:8002` llega al anfitrión del emulador. No uses esa dirección en un móvil físico.
- **Usa HTTPS en el teléfono.** La opción de compilación `AVERIA_ALLOW_LOCAL_HTTP` modifica la validación de Flutter, pero no cambia por sí sola el bloqueo de tráfico sin cifrar de Android. No des por válido HTTP en el APK de release.

### Windows

Instala [Flutter para Windows](https://docs.flutter.dev/platform-integration/windows/setup) y Visual Studio con la carga de desarrollo para escritorio en C++. La API corre en el servidor remoto o en Docker mediante WSL 2; estos comandos son **en PowerShell** en Windows, no dentro de WSL:

```powershell
Set-Location src/lib
if (-not (Test-Path windows)) { flutter create --platforms=windows . }
flutter pub get --enforce-lockfile
flutter run -d windows
```

Para una prueba de compilación nativa usa `flutter build windows --release`. Si la API corre en WSL, prueba primero desde Windows que su dirección responde a `/health`. Usa la dirección HTTPS del servidor si no está en el equipo.

### macOS

Prepara [Flutter y Xcode para macOS](https://docs.flutter.dev/platform-integration/macos/setup). En la copia del cliente:

```bash
cd src/lib
test -d macos || flutter create --platforms=macos .
```

Dentro de `<dict>` de `macos/Runner/DebugProfile.entitlements` y `macos/Runner/Release.entitlements`, añade las claves siguientes solo si no existen:

```xml
<key>com.apple.security.network.client</key><true/>
<key>com.apple.security.files.user-selected.read-only</key><true/>
```

```bash
flutter pub get --enforce-lockfile
flutter run -d macos
```

Para compilar localmente usa `flutter build macos --release`. Verifica en el Mac de destino tanto la conexión como el selector y visor de PDF. No confundas una compilación local con una aplicación firmada, notarizada y distribuible.

## Comprobar, actualizar y resolver problemas

1. **Conectividad:** abre la URL del servidor con `/health` desde el dispositivo que vaya a usar la app. Debes ver `{"status":"ok"}`. Esto no comprueba el proveedor de respuestas.
2. **Recorrido completo:** inicia sesión, pregunta por un código conocido para una versión concreta, abre el PDF desde **Fuentes técnicas** y verifica el fragmento y la página. Con una cuenta de prueba de administrador, añade un PDF autorizado, vuelve a preguntar y confirma que se puede abrir.
3. **Si solo falla el chat:** comprueba que la clave del proveedor sigue activa, que ese modelo está habilitado o, con Ollama, descargado y accesible desde el backend. Revisa `docker compose logs --tail=80 api` con los mismos archivos `-f` de arranque. No compartas logs con datos de taller o credenciales.
4. **El móvil no conecta:** revisa la VPN y la dirección HTTPS; `localhost` y `10.0.2.2` no son la dirección del servidor en un teléfono físico. Un código 400 de host se corrige en `AVERIA_ALLOWED_HOSTS`; si el navegador no llega a `/health`, resuelve primero la red o el certificado.
5. **No se encuentra una cita:** confirma que el PDF tiene texto seleccionable, que la versión del vehículo coincide y que el documento sigue disponible. Si se ha sustituido, repite la búsqueda en una conversación nueva.
6. **Actualizaciones:** haz copia de SQLite, los documentos añadidos y el índice/persistencia antes de cambiar de versión; consérvalos juntos. Actualizar solo el backend no requiere reinstalar el APK si la API sigue siendo compatible. No uses `docker compose down -v` para apagar el servidor; borra volúmenes. Usa `docker compose down` con los mismos archivos de arranque.

Para desarrollo, desde la raíz con las dependencias Python instaladas ejecuta `python -m pytest`. En `src/lib`, ejecuta `flutter analyze` y `flutter test`. La [guía de evaluación](docs/evaluation.md) explica cómo comprobar recuperación y respuestas con una batería de casos. Las pruebas automáticas no sustituyen la comprobación en el dispositivo y con el proveedor de la instalación final.

En `.github/workflows/`, **Compilación** valida la construcción del APK y la imagen; **Tests** ejecuta las suites de Python y Flutter. Al publicar la release, **Entrega de AverIA** toma el commit del tag y verifica que el tag coincide con la versión de `src/lib/pubspec.yaml`. Cuando termine, comprueba que **Assets** contiene `averia-v1.4.0.apk` y que las notas enlazan `ghcr.io/averia-dpg4/averia:v1.4.0`. Prueba la descarga con los permisos del destinatario y la conexión desde el móvil. El tag y el ZIP automático, por sí solos, no verifican ninguna de esas comprobaciones.

## Estructura del repositorio

| Ruta | Contenido |
| --- | --- |
| `src/lib/` | Cliente Flutter: acceso, chat, ajustes de servidor, visor PDF y administración. `assets/icon/` contiene las variantes del icono. |
| `src/api.py`, `src/auth_routes.py`, `src/database/` | API FastAPI, autenticación, permisos y persistencia SQLite. |
| `src/ingest.py`, `src/chunking.py`, `src/indexing.py` | Lectura de PDFs con PyMuPDF/PyMuPDF4LLM, división en fragmentos y construcción del índice. |
| `src/search.py`, `src/chat_context.py`, `src/llm.py` | Búsqueda, versión y contexto de la conversación, y conexión con los proveedores de respuestas. |
| `data/raw/`, `data/evaluation/` | Material de demostración e insumos de evaluación, según la autorización de distribución aplicable. |
| `tests/`, `src/lib/test/`, `docs/evaluation.md` | Pruebas de Python y Flutter, y metodología de evaluación. |
| `Dockerfile`, `compose.yaml`, `compose.ghcr.yaml`, `start.sh`, `.env.example` | Construcción, puesta en marcha y configuración del backend. |
| `.github/workflows/` | Pruebas, compilación y publicación de artefactos. |
