# **AverIA**
Sistema de asistencia técnica y diagnóstico automotriz basado en generación aumentada por recuperación (RAG). El proyecto permite consultar la documentación técnica oficial del vehículo ThermoDrive HTM-240 en lenguaje natural, garantizando respuestas fundamentadas, trazabilidad documental y eliminación de alucinaciones.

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

## Instalación y ejecución

ChromaDB depende de ONNX Runtime. ONNX Runtime publica ruedas para Python 3.11–3.14, pero no para Python 3.15, por lo que `pip` no puede resolver las dependencias en el Python 3.15 de este equipo. Usa Python 3.12 y crea un entorno virtual nuevo desde la raíz del repositorio.

```bash
python3.12 -m venv .venv312
.venv312/bin/python -m pip install --upgrade pip
.venv312/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.venv312/bin/python -m pip install -r requirements.txt
```

En Windows, sustituye `python3.12` por el lanzador `py -3.12` y `.venv312/bin/python` por `.venv312\Scripts\python.exe`.

`ejecutar` extrae el PDF completo del repositorio, crea los fragmentos, calcula los embeddings con `BAAI/bge-m3`, escribe el índice Chroma y muestra los pasajes recuperados con sus citas. Sentence Transformers descarga el modelo en la primera ejecución si aún no está en caché.

También puedes construir el índice una vez y reutilizarlo en consultas posteriores.

```bash
.venv312/bin/python -m src.main indexar
.venv312/bin/python -m src.main consultar "¿Qué significa HTM-0142?" --version V2.0
```

Usa `--pdf` en `indexar` o `ejecutar` para indicar otro PDF con la estructura del corpus. `--db` permite elegir la ubicación del índice. `--exportar-chunks` guarda los fragmentos en el JSON que indiques. Regenera los índices anteriores con `indexar` para aplicar el formato de citas y el filtro por versión.

## Gestión de PDFs individuales

```python
from src.file_manager import add_document, delete_document, replace_document

added = add_document("manual.pdf")
updated = replace_document(added["file_id"], "manual_actualizado.pdf")
print(updated["source_file"], updated["chunk_count"])

deleted = delete_document(added["file_id"])
print(deleted["deleted_file"], deleted["deleted_chunks"])
```

`add_document()` acepta una ruta o un archivo de la interfaz con `name` y `getvalue()`. Guarda el PDF en `data/app/documents` y usa el índice persistente de Chroma. Si usas un `storage_dir` o `db_path` personalizado, pásalo también al sustituir o borrar. `process_files(archivos)` devuelve el resultado o el error de cada PDF.

Cada PDF puede contener uno o más documentos HTM240. El gestor rechaza el PDF completo si el nombre ya existe, algún documento incumple el formato de su tipo o aparece un boletín. El PDF completo del corpus es la única referencia de formato. Si un código ya existe, su nueva versión debe ser estrictamente superior a la que ya existe, contando la del original. Los documentos existentes sin una versión comparable no se pueden actualizar hasta que se defina una.

El PDF original está protegido. Ejecuta `indexar` con el PDF original para que sus fragmentos estén disponibles en la búsqueda. Sustituir un PDF añadido conserva su `file_id` y su ruta. Borrarlo retira solo los chunks de ese archivo. Para cada documento afectado queda vigente la mayor versión aún indexada. Si falla una escritura, el gestor intenta restaurar el índice y propaga el error.

## Fuentes y relaciones

La búsqueda combina TF-IDF y similitud vectorial. Prioriza los identificadores de la pregunta y, si hay espacio entre los resultados, incorpora destinos de referencias y boletines relacionados. Si el apartado citado no figura en el índice, devuelve un pasaje del documento y lo indica. Cada pasaje incluye una cita, su página o intervalo y un enlace `file://…#page=N` al PDF original. El enlace se usa en el equipo donde está el PDF, con un visor que admita el ancla de página. Puedes fijar la versión del vehículo con `--version` y consultar documentos obsoletos con `--incluir-sustituidos`.

La CLI devuelve pasajes citados. El resultado estructurado de `buscar_hibrido_sklearn` incluye `fuente` con los campos que acepta `guardar_respuesta` en SQLite. Para evaluar la recuperación con preguntas CSV, consulta [la guía de evaluación](docs/evaluation.md).

## Chat web

Copia `.env.example` a `.env` y configura `AVERIA_API_KEY`, `AVERIA_MODEL` y `AVERIA_API_URL`. Esta última debe contener la URL completa del endpoint de Chat Completions. El proveedor recibe la pregunta, el historial y los fragmentos recuperados.

```powershell
.\.venv312\Scripts\python.exe -m src.preparar_indice
.\.venv312\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8002
```

Abre http://127.0.0.1:8002. El chat usa la misma colección `manual_mecanica` que la CLI y muestra hasta 20 fuentes de documentos vigentes.

Los nuevos ficheros base se incorporan primero a la rama principal. Las dependencias se mantienen en `requirements.txt`.
