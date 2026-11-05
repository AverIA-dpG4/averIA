# AverIA

Prototipo local de consulta documental con una base vectorial ChromaDB local y un modelo de lenguaje en la nube. La web consulta exclusivamente el índice ya preparado: al arrancar no procesa los PDF.

## Preparación del entorno

Necesitas Python 3.10 o posterior. En PowerShell, desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Preparar el índice una vez

```powershell
python -m src.preparar_indice
```

El comando lee los manuales individuales de `data/raw/ThermoDrive_HTM240_Alumnos_PDF`, excluye el directorio de documentos sustituidos y el PDF completo, y guarda los fragmentos y vectores en `data/averia/chroma/`. La primera ejecución descarga el modelo de embeddings y puede tardar varios minutos. La búsqueda y los embeddings se ejecutan en el ordenador.

Repetir el comando no duplica documentos que no hayan cambiado. Si un documento ya indexado ha cambiado, el proceso se detiene sin sustituirlo: prepara un índice nuevo en otro directorio para no mezclar versiones. Para otro conjunto de PDF, usa `python -m src.preparar_indice --carpeta RUTA`. Solo se admiten PDF con texto extraíble, de hasta 20 MB.

## Arrancar y consultar

Crea un archivo `.env` en la raíz del proyecto con una clave y un identificador de modelo habilitado para tu cuenta:

```dotenv
AVERIA_API_KEY=tu-clave
AVERIA_MODEL=identificador-del-modelo
```

El archivo se lee al arrancar y está excluido de Git. Las variables del entorno, si ya existen, tienen prioridad. Inicia el servicio desde la raíz del proyecto:

```powershell
python -m uvicorn src.main:app --host 127.0.0.1 --port 8002
```

Abre http://127.0.0.1:8002, escribe una pregunta y consulta la respuesta y los fragmentos con sus páginas. Puedes continuar la conversación en la misma página. La documentación de la API está en http://127.0.0.1:8002/docs. No guardes la clave en archivos compartidos o en el repositorio. Si no puedes activar el entorno virtual, utiliza `.\.venv\Scripts\python.exe` en lugar de `python`.

Por defecto se usa el endpoint compatible con Chat Completions de OpenCode Go. `AVERIA_API_URL` permite usar otro endpoint compatible; configura también el modelo y una clave válidos. OpenCode Go está orientado a clientes y tráfico de agentes de programación: confirma con el proveedor que este uso de consulta documental está admitido antes de depender de él. Comprueba también las condiciones y la autorización para enviar información de los manuales antes de consultar documentos reales. Se envían la pregunta, hasta diez mensajes previos y los fragmentos recuperados, no el PDF completo.

`AVERIA_DATA_DIR` permite elegir otro directorio para la base local; usa el mismo valor al preparar el índice y al arrancar. Mantén una copia de seguridad si necesitas conservar el índice. `AVERIA_EMBEDDING_MODEL` permite cambiar el modelo de embeddings; por defecto es `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Un índice solo se puede consultar con el modelo con el que se creó. Para cambiarlo, prepara un índice nuevo en otro directorio.

## Pruebas

```powershell
python -m pytest -q
```

Las pruebas automáticas simulan los embeddings y el proveedor de generación. La prueba real del proveedor requiere credenciales y un modelo habilitado para la cuenta.

## Limitaciones

- Prototipo local sin autenticación: usa `127.0.0.1` y no lo expongas a la red.
- Los PDF deben contener texto extraíble; no hay OCR.
- Las fuentes mostradas son fragmentos recuperados: el sistema no verifica cada afirmación ni garantiza que la respuesta sea correcta. Contrasta el documento original.
- No identifica automáticamente versiones vigentes o aplicables ni conserva conversaciones o registros persistentes de consultas.
- La calidad de recuperación, el umbral y el tratamiento de tablas y contenido entre páginas deben evaluarse con preguntas reales.
- La colección local de ChromaDB está pensada para el corpus del prototipo.
