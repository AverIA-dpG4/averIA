# **AverIA**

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

AverIA usa Flutter en `src/lib`, una API FastAPI en `src/api.py`, SQLite para cuentas y conversaciones, y Chroma para el índice documental. El modelo de embeddings se ejecuta en CPU. El proveedor en la nube recibe la pregunta, el historial reciente y hasta cinco fragmentos pertinentes.

### Backend con Docker Compose

Requiere Docker con el complemento Compose. Si aún no tienes `.env`, créalo desde la raíz del proyecto:

```bash
cp .env.example .env
```

En `.env`, selecciona un proveedor y pega su clave:

- `AVERIA_LLM_PROVIDER=groq` y `GROQ_API_KEY` usan GPT-OSS 20B. Consulta [las cuotas del plan gratuito](https://console.groq.com/docs/rate-limits).
- `AVERIA_LLM_PROVIDER=gemini` y `GEMINI_API_KEY` usan Gemini 3.1 Flash-Lite. Consulta [los términos adicionales de Google](https://aistudio.google.com/docs/terms) antes de ofrecer la app a usuarios del EEE.

```bash
docker compose up --build -d
docker compose logs -f api
```

La primera vez descarga BGE-M3 e indexa el manual base en CPU. Si el Hub muestra un aviso de descarga anónima, añade un token de lectura en `HF_TOKEN` en `.env` y recrea el contenedor. Tras una carga completa en la caché, puedes activar `HF_HUB_OFFLINE=1`. Esto solo deshabilita el acceso a Hugging Face. Groq o Gemini siguen necesitando conexión. El servidor precalienta BGE-M3 antes de aceptar peticiones. Cuando la API esté lista, `curl -fsS http://127.0.0.1:8002/health` devuelve `{"status":"ok"}`. Si cambias `AVERIA_PORT`, usa ese mismo puerto al arrancar Flutter. Compose conserva SQLite, los PDFs añadidos, el índice y la caché del modelo en volúmenes con nombre. Para detener el servicio y conservar los volúmenes, usa `docker compose down`.

### Cliente Flutter

Usa Flutter 3.44 o posterior con Dart 3.13 o posterior. En Linux, instala `zenity` o `kdialog` para seleccionar PDFs. Consulta la instalación de [Flutter para Linux](https://docs.flutter.dev/platform-integration/linux/setup) y de [Flutter con un SDK Android](https://docs.flutter.dev/platform-integration/android/setup). Ejecuta desde la raíz:

```bash
cd src/lib
flutter pub get
flutter run -d linux
```

En el emulador oficial de Android, el cliente de desarrollo usa `http://10.0.2.2:8002`. Obtén el ID con `flutter devices` y arranca con `flutter run -d ID_DEL_EMULADOR`. Puedes definir otra URL con `--dart-define=AVERIA_API_URL=https://tu-servidor`. Para distribuir el cliente, configura HTTPS en el servidor y usa esa URL en la compilación.

Registra un usuario desde Flutter. Si debe administrar documentos, ejecuta desde la raíz:

```bash
docker compose exec api python -m src.auth_routes administrador@example.com
```

Cierra la sesión y vuelve a entrar. La pestaña Documentos permite añadir, sustituir o retirar PDFs incorporados por un administrador. El manual consolidado se protege como base del corpus. Indica la versión del vehículo al crear un chat si la conoces. Las citas de cada respuesta incluyen el código del documento, su página y el fragmento conservado en el historial.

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
- Los PDFs gestionados deben ajustarse al formato del corpus. El gestor conserva el mayor número de revisión por código documental y limita la incorporación de boletines a los del corpus original. Al indicar la versión del vehículo, la búsqueda selecciona la revisión aplicable más reciente y puede recuperar revisiones anteriores de compatibilidad declarada.
- Ejecuta `.venv312/bin/python -m src.main search "¿Qué significa HTM-0142?" --version V2.0` para comprobar la recuperación en local. Utiliza el mismo índice que la API. Para reindexar un servicio en funcionamiento, detén primero el proceso que lo usa.
- Si tienes datos previos, guarda una copia de `data/app` y `data/processed` antes de migrar. Los volúmenes Docker empiezan vacíos. El módulo de SQLite conserva y amplía el esquema actual de `data/app/averia.db`.
- Desde la raíz, ejecuta `.venv312/bin/python -m pytest`. Desde `src/lib`, ejecuta `flutter analyze` y `flutter test`. Para medir la calidad de recuperación, utiliza [la guía de evaluación](docs/evaluation.md).
