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

## Chat web de AverIA

Desde la raíz del repositorio, instala las dependencias en el entorno virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configura `AVERIA_API_KEY`, `AVERIA_MODEL` y `AVERIA_API_URL` en el entorno o copia `.env.example` a `.env` y completa las tres variables.
`AVERIA_API_URL` debe contener la URL completa del endpoint de Chat Completions. La generación envía al proveedor la pregunta, el historial y los fragmentos recuperados.

```powershell
.\.venv\Scripts\python.exe -m src.preparar_indice
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8002
```

La preparación usa el PDF consolidado y el chunking de main. La primera ejecución puede descargar el modelo local BAAI/bge-m3. La búsqueda híbrida del chat lee la colección `manual_mecanica` de `data/processed/chroma_db`. El índice del prototipo anterior, en `data/averia/chroma`, se conserva por separado.

Abre http://127.0.0.1:8002 para consultar o http://127.0.0.1:8002/docs para ver la API.
