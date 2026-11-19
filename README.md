# AverIA

Asistente técnico para consultar la documentación del ThermoDrive HTM-240.

## Instalación y ejecución

ChromaDB depende de ONNX Runtime. ONNX Runtime publica ruedas para Python 3.11–3.14, pero no para Python 3.15, por lo que `pip` no puede resolver las dependencias en el Python 3.15 de este equipo. Usa Python 3.12 y crea un entorno virtual nuevo desde la raíz del repositorio.

```bash
python3.12 -m venv .venv312
.venv312/bin/python -m pip install --upgrade pip
.venv312/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.venv312/bin/python -m pip install -r requirements.txt
.venv312/bin/python -m src.main consultar "¿Qué significa HTM-0142?" --version V2.0
```

En Windows, sustituye `python3.12` por el lanzador `py -3.12` y `.venv312/bin/python` por `.venv312\Scripts\python.exe`.

`ejecutar` extrae el PDF completo del repositorio, crea los fragmentos, calcula los embeddings con `BAAI/bge-m3`, escribe el índice Chroma y muestra los pasajes recuperados con sus citas. Sentence Transformers descarga el modelo en la primera ejecución si aún no está en caché.

También puedes construir el índice una vez y reutilizarlo en consultas posteriores.

```bash
.venv312/bin/python -m src.main indexar
.venv312/bin/python -m src.main consultar "¿Qué significa HTM-0142?" --version V2.0
```

Usa `--pdf` en `indexar` o `ejecutar` para indicar otro PDF con la estructura del corpus. `--db` permite elegir la ubicación del índice. `--exportar-chunks` guarda los fragmentos en el JSON que indiques. Regenera los índices anteriores con `indexar` para aplicar el formato de citas y el filtro por versión.

<<<<<<< HEAD
## Gestión de PDFs individuales

```python
from src.gestor_archivos import add_document, delete_document, replace_document

added = add_document("manual.pdf")
updated = replace_document(added["file_id"], "manual_actualizado.pdf")
print(updated["source_file"], updated["chunk_count"])

deleted = delete_document(added["file_id"])
print(deleted["deleted_file"], deleted["deleted_chunks"])
```

Las tres funciones aceptan `storage_dir` (por defecto, `data/app/documents`) y `db_path` (por defecto, `data/processed/chroma_db`). Si usas un índice con PDFs añadidos individualmente, recuerda que `indexar` reconstruye la colección del corpus. Puedes usar otro `db_path` para mantener ambas colecciones en bases separadas.

El índice del corpus guarda `source_file` como ruta absoluta y deriva los IDs de sus chunks de los códigos internos. En el gestor, `file_id` es la ruta relativa del PDF dentro de `storage_dir`. Las altas asignan un directorio único por PDF, por lo que dos archivos pueden tener el mismo nombre y contener los mismos `doc_id`. Al sustituir un PDF se mantienen su `file_id` y su `source_file`, incluido el nombre original. Los chunks nuevos reciben IDs de una revisión nueva. El gestor localiza los chunks anteriores por `source_file`, lo que también permite operar sobre PDFs ya indexados por ruta absoluta dentro de `storage_dir`.

`replace_document()` lanza `FileNotFoundError` si falta el PDF. `delete_document()` elimina lo que quede del PDF o de sus chunks y, si ya faltan ambos, devuelve `deleted_file=False` y `deleted_chunks=0`. Las rutas absolutas, los recorridos con `..` y los enlaces que redirigen el destino se rechazan con `ValueError`.

El gestor prepara el PDF y sus embeddings antes de escribir. Aplica los cambios en Chroma antes de sustituir o borrar el archivo. Si una escritura falla, intenta restaurar las filas anteriores y propaga el error. Si también falla esa restauración, el error indica que el índice puede haber quedado incompleto. Las operaciones del gestor se serializan dentro de un proceso. Un cierre abrupto del proceso entre la escritura en Chroma y la operación sobre el PDF puede requerir recuperar el índice.
=======
Para añadir un PDF subido desde la interfaz (un objeto con `name` y `getvalue()`):

```python
from src.file_manager import add_document

resultado = add_document(archivo_subido)
```

`add_document` guarda el PDF en `data/raw`, crea sus chunks y embeddings y los añade a Chroma sin borrar otros PDF. Devuelve el nombre, la ruta, el número de chunks y el estado. Si el nombre ya existe, guarda el nuevo archivo con un sufijo. Los PDF sin estructura HTM240 se fragmentan por páginas; necesitan texto extraíble, ya que no se incorpora OCR. `process_files(archivos)` permite añadir varios y devuelve el resultado o error de cada uno.

La indexación actualiza únicamente los chunks de los PDF recibidos. Los identificadores de los chunks generados incluyen un identificador del archivo para evitar colisiones entre PDF.
>>>>>>> 15e96266f70bfbd4b8374b285c99babe8cdb7a35

## Fuentes y relaciones

La búsqueda combina TF-IDF y similitud vectorial. Prioriza los identificadores de la pregunta y, si hay espacio entre los resultados, incorpora destinos de referencias y boletines relacionados. Si el apartado citado no figura en el índice, devuelve un pasaje del documento y lo indica. Cada pasaje incluye una cita, su página o intervalo y un enlace `file://…#page=N` al PDF original. El enlace se usa en el equipo donde está el PDF, con un visor que admita el ancla de página. Puedes fijar la versión del vehículo con `--version` y consultar documentos obsoletos con `--incluir-sustituidos`.

La CLI devuelve pasajes citados. La generación de respuestas con un LLM y la interfaz siguen pendientes. El resultado estructurado de `buscar_hibrido_sklearn` incluye `fuente` con los campos que acepta `guardar_respuesta` en SQLite. Para evaluar la recuperación con preguntas CSV, consulta [la guía de evaluación](docs/evaluation.md).

Los nuevos ficheros base se incorporan primero a la rama principal. Las dependencias se mantienen en `requirements.txt`.
