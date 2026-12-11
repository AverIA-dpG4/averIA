# **AverIA**

[![Compilación](https://github.com/AverIA-dpG4/averIA/actions/workflows/compilacion.yml/badge.svg?branch=main&event=push)](https://github.com/AverIA-dpG4/averIA/actions/workflows/compilacion.yml)
[![Tests](https://github.com/AverIA-dpG4/averIA/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/AverIA-dpG4/averIA/actions/workflows/tests.yml)

Sistema de asistencia técnica y diagnóstico automotriz basado en generación aumentada por recuperación (RAG). El proyecto permite consultar la documentación técnica oficial del vehículo ThermoDrive HTM-240 en lenguaje natural, con respuestas apoyadas en fragmentos del manual y citas verificables.

## Sobre los ficheros base

Todos los ficheros vacíos se deben subir por primera vez desde Main. Una vez subidos, se trabajará con ellos desde las ramas.

## Sobre las librerías

En el fichero requirements.txt se deben agregar las librerías que se utilicen. Se debe utilizar el mismo formato para todas las librerías agregadas. El objetivo del fichero es instalar todas las librerías con _pip install_.

## Guía de GIT y gestión de ramas

### Básicos

#### **Para trabajar en tu rama:**

git add *fichero_por_añadir*
**para subir todo a repositiorio local:**
git add .
git commit -m "información sobre los cambios"
**para subir los cambios a la rama:**
git push
**para bajar cambios de repositorio remoto a local:**
git pull

### Uso de ramas

**crear rama:**
git branch *nombre-de-la-rama*

**crear rama y entrar en ella:**
git checkout -b *nombre-de-la-rama*

**subir rama a github por primera vez:**
git push -u origin *nombre-de-la-rama*

**cambiar de rama:**
git checkout *nombre-de-la-rama*

**actualiza con la rama principal (main):**
git pull origin *main*

**fusiona tu rama de trabajo:**
git merge *nombre-de-la-rama*

**ADVERTENCIA:** siempre hacer git pull en la rama en la que se va a trabajar antes de empezar

## Ejecutar AverIA

AverIA usa Flutter en `src/lib`, una API FastAPI en `src/api.py`, SQLite para cuentas y conversaciones, y Chroma para el índice documental. El modelo de embeddings se ejecuta en CPU. El proveedor de respuestas recibe la pregunta, el historial reciente y hasta ocho fragmentos pertinentes.

### Arranque con un comando

En Linux con Docker, Compose y Flutter disponibles, ejecuta desde la raíz:

```bash
bash start.sh --build
```

El script solicita el proveedor, el modelo y la clave o URL si hace falta y espera a que la API esté lista antes de abrir Flutter. Usa `bash start.sh --configure` para cambiar el proveedor o el modelo y `bash start.sh --help` para ver las opciones. Tras la primera ejecución, basta con `bash start.sh`. Para ejecutar solo el backend, añade `--backend-only`. Con `--local` se usa Python 3.12 y el entorno `.venv312`.

En macOS, configura Flutter y Xcode y genera el destino con `(cd src/lib && flutter create --platforms=macos .)`. En `src/lib/macos/Runner/DebugProfile.entitlements` y `Release.entitlements`, añade estas claves dentro de `<dict>` si no existen:

```xml
<key>com.apple.security.network.client</key>
<true/>
<key>com.apple.security.files.user-selected.read-only</key>
<true/>
```

Así el cliente puede conectar con la API y leer el PDF elegido por el usuario. Consulta la [guía de Flutter para macOS](https://docs.flutter.dev/platform-integration/macos/building).

En Windows, usa Docker Desktop con integración WSL 2 y ejecuta `bash start.sh --backend-only --build` en WSL. En PowerShell, abre la misma copia del proyecto y ejecuta:

```powershell
Set-Location src/lib
flutter create --platforms=windows .
flutter pub get
flutter run -d windows
```

Configura Visual Studio con la carga de desarrollo de escritorio en C++ para Windows. Si cambiaste `AVERIA_PORT`, añade `--dart-define=AVERIA_API_URL=http://127.0.0.1:TU_PUERTO` al comando de Flutter.

### Desplegar una release

Para instalar el backend desde la imagen de GHCR y conectar el APK, sigue el [manual de despliegue](DEPLOY.md).

### Backend con Docker Compose

Requiere Docker con el complemento Compose. Si aún no tienes `.env`, créalo desde la raíz del proyecto:

```bash
cp .env.example .env
```

En `.env`, selecciona un proveedor y configura su conexión.

- `AVERIA_LLM_PROVIDER=groq` y `GROQ_API_KEY` usan GPT-OSS 20B. Consulta [las cuotas del plan gratuito](https://console.groq.com/docs/rate-limits).
- Para Gemini, selecciona `AVERIA_LLM_PROVIDER=gemini`, añade `GEMINI_API_KEY` y elige el modelo en `AVERIA_GEMINI_MODEL`. Consulta [los términos adicionales de Google](https://aistudio.google.com/docs/terms) antes de ofrecer la app a usuarios del EEE.
- Para usar tu propio servidor, consulta [Ollama en un servidor con GPU](#ollama-en-un-servidor-con-gpu).

```bash
docker compose up --build -d
docker compose logs -f api
```

La primera vez descarga BGE-M3 e indexa el manual base en CPU. Si el Hub muestra un aviso de descarga anónima, añade un token de lectura en `HF_TOKEN` en `.env` y recrea el contenedor. Tras una carga completa en la caché, puedes activar `HF_HUB_OFFLINE=1`. Esto solo deshabilita el acceso a Hugging Face. Groq o Gemini siguen necesitando conexión. El servidor precalienta BGE-M3 antes de aceptar peticiones. Cuando la API esté lista, `curl -fsS http://127.0.0.1:8002/health` devuelve `{"status":"ok"}`. Si cambias `AVERIA_PORT`, usa ese mismo puerto al arrancar Flutter. Compose conserva SQLite, los PDFs añadidos, el índice y la caché del modelo en volúmenes con nombre. Para detener el servicio y conservar los volúmenes, usa `docker compose down`.

### Ollama en un servidor con GPU

1. Instala Ollama en el servidor con la RTX y descarga un modelo local. `qwen2.5:7b` es el modelo de ejemplo y puedes cambiarlo por otro que tengas instalado. Si ejecutas Ollama en un contenedor, configura el acceso a la RTX según la [guía de Ollama para Docker con NVIDIA](https://docs.ollama.com/docker#nvidia-gpu).

   ```bash
   ollama pull qwen2.5:7b
   ```

2. Si el backend se conecta por red, configura `OLLAMA_HOST` en el servidor con su IP privada y el puerto `11434`. En Linux con systemd, ejecuta `sudo systemctl edit ollama.service` y añade este bloque con la IP del servidor. Después ejecuta `sudo systemctl restart ollama`.

   ```ini
   [Service]
   Environment="OLLAMA_HOST=192.168.1.50:11434"
   ```

   Limita el acceso a ese puerto al backend por LAN o VPN, ya que el servicio de Ollama es accesible sin clave. Con el backend y Ollama instalados directamente en la misma máquina puedes usar `http://127.0.0.1:11434`. Si el backend está en Docker, usa una dirección del servidor alcanzable desde el contenedor. [Configuración de red de Ollama](https://docs.ollama.com/faq#how-can-i-expose-ollama-on-my-network)

3. En el `.env` de AverIA, pon la URL base del servidor.

   ```dotenv
   AVERIA_LLM_PROVIDER=ollama
   AVERIA_OLLAMA_URL=http://192.168.1.50:11434
   AVERIA_OLLAMA_MODEL=qwen2.5:7b
   ```

4. Arranca AverIA con `bash start.sh --build` o `bash start.sh --local`. Con Compose puedes comprobar desde el contenedor si la URL responde y el modelo aparece en el listado.

   ```bash
   docker compose exec -T api python -c 'import os, urllib.request; print(urllib.request.urlopen(os.environ["AVERIA_OLLAMA_URL"].rstrip("/") + "/api/tags", timeout=5).read().decode())'
   ```

   Haz una pregunta en Flutter, abre sus fuentes técnicas y ejecuta `ollama ps` en el servidor para ver cuánto del modelo está en la GPU. Si aparece un tiempo de espera al cargarlo por primera vez, puedes precargarlo en el servidor con `ollama run qwen2.5:7b "Hola"`. [Uso de GPU y precarga en Ollama](https://docs.ollama.com/faq#how-can-i-tell-if-my-model-was-loaded-onto-the-gpu)

### Cliente Flutter

Usa Flutter 3.44 o posterior con Dart 3.13 o posterior. En Linux, instala `zenity` o `kdialog` para seleccionar PDFs. Consulta la instalación de [Flutter para Linux](https://docs.flutter.dev/platform-integration/linux/setup) y de [Flutter con un SDK Android](https://docs.flutter.dev/platform-integration/android/setup). Ejecuta desde la raíz:

```bash
cd src/lib
flutter pub get
flutter run -d linux
```

En el emulador oficial de Android, el cliente en modo debug usa por defecto `http://10.0.2.2:8002`. Obtén el ID con `flutter devices` y arranca con `flutter run -d ID_DEL_EMULADOR`.

Abre **URL del servidor** en la pantalla de acceso o en **Perfil y ajustes**. Introduce el dominio o la IP, con puerto si hace falta. Por ejemplo, `averia.ejemplo:8443` se interpreta como HTTPS. Añade el prefijo del proxy si lo hay y omite el sufijo `/api`, que añade la app. **Usar valor de compilación** recupera el destino de `--dart-define=AVERIA_API_URL=...`. La app conserva el destino elegido al reiniciarse y pide iniciar sesión cuando cambia de servidor.

El APK de la demo admite HTTP explícito hacia loopback y direcciones IPv4 privadas literales. En el móvil, introduce `http://192.168.1.23:8002` con la IP del equipo que sirve el backend en la misma red Wi-Fi. Usa una cuenta de prueba y una red de confianza.

Compose publica por defecto en loopback. Para la demo con un móvil físico, añade a `.env` estos valores con la IP local del equipo que ejecuta Docker y aplica el cambio con `docker compose up -d`.

```dotenv
AVERIA_BIND_IP=192.168.1.23
AVERIA_ALLOWED_HOSTS=127.0.0.1,localhost,10.0.2.2,192.168.1.23
```

Comprueba desde el móvil que responde `http://192.168.1.23:8002/health`. Si Docker corre dentro de WSL2 en modo NAT, usa un puerto del anfitrión alcanzable por el móvil. En el emulador oficial puedes mantener Compose en loopback y usar `http://10.0.2.2:8002`.

Para compilar localmente el APK de demo desde `src/lib`:

```bash
flutter build apk --release --dart-define=AVERIA_ALLOW_LOCAL_HTTP=true
```

En un APK release compilado sin esa opción, usa HTTPS con un certificado válido para el dominio o IP del servidor.

Registra un usuario desde Flutter. Si debe administrar documentos, ejecuta desde la raíz:

```bash
docker compose exec api python -m src.auth_routes administrador@example.com
```

Cierra la sesión y vuelve a entrar. La pestaña Documentos permite añadir, sustituir o retirar PDFs incorporados por un administrador. El manual consolidado se protege como base del corpus. Indica la versión del vehículo al crear un chat si la conoces. Las citas de cada respuesta incluyen el código del documento, su página y el fragmento conservado en el historial.

En el chat, abre **Fuentes técnicas** y elige **Abrir PDF** para consultar la página citada. El visor necesita que el PDF original y el fragmento de la cita sigan disponibles en el servidor. En **Administración → Documentos**, pulsa el nombre de un PDF añadido o elige **Abrir PDF** en sus opciones para leerlo desde la primera página.

Edita la lista de preguntas en [sugerencias.json](src/lib/assets/sugerencias.json). La aplicación mezcla la lista al iniciar sesión y muestra hasta cuatro sugerencias por grupo. Usa **Ver otras preguntas** para cambiar de grupo. Vuelve a lanzar Flutter después de editar el archivo.

### Backend local sin Docker

Usa Python 3.12. Estos comandos son para Linux:

```bash
python3.12 -m venv .venv312
.venv312/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.9.1
.venv312/bin/python -m pip install -r requirements.txt
.venv312/bin/python -m src.main index --if-needed
.venv312/bin/python -m uvicorn src.api:app --host 127.0.0.1 --port 8002 --workers 1
```

En Windows, crea el entorno con `py -3.12 -m venv .venv312` y usa `.venv312\Scripts\python.exe`. Copia `.env.example` a `.env` y configura el proveedor igual que para Docker. Para dar permisos administrativos en local, ejecuta `.venv312/bin/python -m src.auth_routes administrador@example.com`.

### Corpus, mantenimiento y pruebas

- El directorio `data/raw` contiene el material original y se incluye en la imagen Docker. Conserva los PDFs de trabajo incorporados desde la aplicación y su índice juntos en el volumen de estado.
- Los PDFs gestionados deben ajustarse al formato del corpus. La búsqueda resuelve la revisión vigente por código de documento y versión del vehículo. Si una revisión nueva se aplica solo a V2.0, una revisión anterior sigue disponible para V1.0 y V1.1 si declara esa compatibilidad. Este cálculo también se aplica a los índices existentes.
- En un chat con **Todas las versiones**, AverIA pide la versión si el documento solicitado tiene revisiones distintas según el vehículo. También puedes pedir una revisión concreta o comparar versiones. Una repregunta como «¿y en V2.0?» conserva el tema de la consulta anterior.
- Ejecuta `.venv312/bin/python -m src.main search "¿Qué significa HTM-0142?" --version V2.0` para comprobar la recuperación en local. Utiliza el mismo índice que la API. Para reindexar un servicio en funcionamiento, detén primero el proceso que lo usa.
- Si tienes datos previos, guarda una copia de `data/app` y `data/processed` antes de migrar. Los volúmenes Docker empiezan vacíos. El módulo de SQLite conserva y amplía el esquema actual de `data/app/averia.db`.
- Desde la raíz, ejecuta `.venv312/bin/python -m pytest`. Desde `src/lib`, ejecuta `flutter analyze` y `flutter test`. Para medir la calidad de recuperación, utiliza [la guía de evaluación](docs/evaluation.md).

La guía de [evaluación](docs/evaluation.md) incluye la batería de regresión del ThermoDrive y los comandos para medir la recuperación y las respuestas.

## Ensayar y preparar una release

Los pull requests hacia `main` y los ensayos manuales comprueban Flutter, guardan el APK en **Artifacts** y compilan la imagen Linux amd64. El parámetro manual `allow_local_http` permite ensayar el APK con o sin HTTP local. Los APK de la demo permiten HTTP local. La variable de Actions `AVERIA_API_URL` es opcional y contiene la URL por defecto de compilación.

Para entregar una versión, actualiza `version` en `src/lib/pubspec.yaml` y publica una GitHub Release cuyo tag coincida con esa versión (por ejemplo, `vX.Y.Z` para `X.Y.Z+N`). El commit del tag debe contener el workflow. GitHub ofrece automáticamente el ZIP del código fuente. Una vez superados los tests y la compilación, Actions publica la imagen del backend en GHCR con el tag de la release, adjunta `averia-vX.Y.Z.apk` y añade el enlace al paquete a las notas existentes. La publicación de la release requiere que el repositorio permita añadir adjuntos después de publicarla. Gradle utiliza actualmente una firma de debug para el APK release. Los runners nuevos pueden firmar con claves distintas, por lo que actualizar una instalación previa requiere usar la misma clave.
